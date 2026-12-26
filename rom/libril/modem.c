/*
 * libmodem-ril.so: connects Android's phone service to this chip's modem.
 *
 * It is Google's reference library (Apache 2.0, fetched by rom/inputs/prepare.sh) with
 * what this modem does differently, and with a gate in front of the modem.
 *
 * iball.modem.mode says what may pass: "all", or "signal" for SIM, network and signal
 * strength only. Then calls, SMS and packet data are refused here, whatever Android asks.
 *
 * Copyright 2026 The android_device_iball_7271hd70 authors. SPDX-License-Identifier: Apache-2.0
 */
#include <arpa/inet.h>
#include <limits.h>
#include <net/if.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/system_properties.h>
#include <unistd.h>

#include "at_tok.c"
#include "atchannel.c"
#include "misc.c"
#undef LOG_TAG

static bool everything;

/* what "signal" mode lets through; '=' stands for exactly this command */
static const char *const harmless[] = {
	"=AT", "ATE0Q0V1", "=ATS0=0", "=AT+CMEE=1", "AT+CREG", "AT+CGREG", "AT+CFUN", "AT+CPIN", "=AT+CSQ",
	"AT+COPS", "=AT+CIMI", "=AT+CGSN", "=AT+CGMR", "AT+CTEC", "=AT+WNAM", "AT+ERAT", "=AT+CGATT=0", "=AT+CSCS=\"HEX\"",
	"AT+CRSM=176,", "AT+CRSM=178,", "AT+CRSM=192,", "AT+CRSM=242,", /* reading the SIM, not writing */
};

static bool allowed(const char *command)
{
	size_t i;

	if (everything)
		return true;
	/* several commands in one line: only the operator's name is asked that way */
	if (strchr(command, ';') && strncmp(command, "AT+COPS=3,", 10))
		return false;
	for (i = 0; i < sizeof(harmless) / sizeof(*harmless); i++) {
		const char *known = harmless[i];

		if (*known == '=' ? !strcmp(command, known + 1) : !strncmp(command, known, strlen(known)))
			return true;
	}
	return false;
}

static int refused(ATResponse **answer)
{
	if (answer)
		*answer = NULL;
	return AT_ERROR_GENERIC;
}

/* every command of the reference library passes here */
#define at_send_command(c, r) (allowed(c) ? (at_send_command)(c, r) : refused(r))
#define at_send_command_singleline(c, p, r) (allowed(c) ? (at_send_command_singleline)(c, p, r) : refused(r))
#define at_send_command_multiline(c, p, r) (allowed(c) ? (at_send_command_multiline)(c, p, r) : refused(r))
#define at_send_command_numeric(c, r) (allowed(c) ? (at_send_command_numeric)(c, r) : refused(r))
#define at_send_command_sms(c, d, p, r) (allowed(c) ? (at_send_command_sms)(c, d, p, r) : refused(r))

static void heard(const char *line, const char *sms);
static void check_data(void *unused);
#define at_open(fd, handler) at_open(fd, heard)
#define RIL_Init reference_init
#include "reference-ril.c"
#undef RIL_Init

/*
 * A refused SIM: the modem says "+CREG: 3, area, cell, kind, cause" once and then 0, while it
 * stays with the network for emergency calls. Android wants to know both.
 */
static int refusal;
static bool emergency_only;

static void note_registration(const char *news)
{
	char copy[80], *line = copy, *skip;
	int state, kind, cause = 0;

	strlcpy(copy, news, sizeof(copy));
	if (at_tok_start(&line) || at_tok_nextint(&line, &state))
		return;
	emergency_only = (state == 0 || state == 3) && at_tok_hasmore(&line);
	if (state == 1 || state == 5)
		refusal = 0;
	if (state == 3 && !at_tok_nextstr(&line, &skip) && !at_tok_nextstr(&line, &skip) && !at_tok_nextint(&line, &kind) &&
	    !at_tok_nextint(&line, &cause))
		refusal = cause;
}

/* a call or message that arrives in "signal" mode isn't passed on */
static void heard(const char *line, const char *sms)
{
	static const char *const service[] = { "RING", "+CRING", "NO CARRIER", "+CCWA", "+CMT", "+CDS", "+CUSD" };
	size_t i;

	for (i = 0; !everything && i < sizeof(service) / sizeof(*service); i++)
		if (!strncmp(line, service[i], strlen(service[i])))
			return;
	if (!strncmp(line, "+CREG:", 6))
		note_registration(line);
	if (!strncmp(line, "+CGEV:", 6)) { /* no commands are possible here, so later */
		if (strstr(line, "DEACT") || strstr(line, "DETACH"))
			RIL_requestTimedCallback(check_data, NULL, NULL);
		return;
	}
	onUnsolicited(line, sms);
}

/* The reference library looks at the SIM once, too early for this modem. */
static void wait_for_sim(void *tries)
{
	static const struct timeval second = { 1, 0 };
	int left = (int)(intptr_t)tries;

	if (sState != RADIO_STATE_ON)
		return;
	if (getSIMStatus() == SIM_NOT_READY && left > 0) {
		RIL_requestTimedCallback(wait_for_sim, (void *)(intptr_t)(left - 1), &second);
		return;
	}
	onSIMReady(); /* where messages go; the gate stops it in "signal" mode */
	RIL_onUnsolicitedResponse(RIL_UNSOL_RESPONSE_SIM_STATUS_CHANGED, NULL, 0);
}

/* +CSQ has two numbers here, and the reference library wants those of its emulator */
static void signal_strength(RIL_Token t)
{
	RIL_SignalStrength_v10 s;
	ATResponse *answer = NULL;
	char *line;

	memset(&s, 0xff, sizeof(s)); /* -1: not there */
	s.GW_SignalStrength.signalStrength = s.GW_SignalStrength.bitErrorRate = 99;
	s.LTE_SignalStrength.signalStrength = 99;
	s.LTE_SignalStrength.rsrp = s.LTE_SignalStrength.rsrq = s.LTE_SignalStrength.rssnr = INT_MAX;
	s.LTE_SignalStrength.cqi = s.LTE_SignalStrength.timingAdvance = INT_MAX;
	s.TD_SCDMA_SignalStrength.rscp = INT_MAX;
	if (!at_send_command_singleline("AT+CSQ", "+CSQ:", &answer) && answer->success) {
		line = answer->p_intermediates->line;
		if (!at_tok_start(&line) && !at_tok_nextint(&line, &s.GW_SignalStrength.signalStrength))
			at_tok_nextint(&line, &s.GW_SignalStrength.bitErrorRate);
	}
	at_response_free(answer);
	RIL_onRequestComplete(t, RIL_E_SUCCESS, &s, sizeof(s));
}

/* +CREG: 2, state, "area", "cell", kind of network */
static void registration(int request, RIL_Token t)
{
	/* 3GPP's numbers to Android's: GSM, GSM, UMTS, EDGE, HSDPA, HSUPA, HSPA, HSPA+ */
	static const char *const kinds[] = { "16", "16", "3", "2", "9", "10", "11", "15" };
	bool voice = request == RIL_REQUEST_VOICE_REGISTRATION_STATE;
	char *fields[15] = { "0" }, state[12], area[12], cell[12], cause[12], *line;
	int skip, now = 0, lac = -1, cid = -1, kind = -1;
	ATResponse *answer = NULL;

	if ((voice ? at_send_command_singleline("AT+CREG?", "+CREG:", &answer)
		   : at_send_command_singleline("AT+CGREG?", "+CGREG:", &answer)) || !answer->success)
		goto done;
	line = answer->p_intermediates->line;
	if (at_tok_start(&line) || at_tok_nextint(&line, &skip) || at_tok_nextint(&line, &now))
		goto done;
	/* 10 more: only emergency calls are possible */
	snprintf(state, sizeof(state), "%d", voice && emergency_only && !now ? (refusal ? 13 : 10) : now);
	fields[0] = state;
	if (voice && refusal) {
		snprintf(cause, sizeof(cause), "%d", refusal);
		fields[13] = cause;
	}
	if (at_tok_hasmore(&line) && !at_tok_nexthexint(&line, &lac) && !at_tok_nexthexint(&line, &cid)) {
		snprintf(area, sizeof(area), "%x", lac);
		snprintf(cell, sizeof(cell), "%x", cid);
		fields[1] = area;
		fields[2] = cell;
		s_lac = lac;
		s_cid = cid;
		if (at_tok_hasmore(&line) && !at_tok_nextint(&line, &kind) && kind >= 0 && kind < 8)
			fields[3] = (char *)kinds[kind];
	}
	if (!voice && !everything && (now == 1 || now == 5)) /* the modem joins packet data by itself */
		at_send_command("AT+CGATT=0", NULL);
done:
	at_response_free(answer);
	RIL_onRequestComplete(t, RIL_E_SUCCESS, fields, (voice ? 15 : 6) * sizeof(*fields));
}

/* one application on the card, not the emulator's three */
static void card_status(RIL_Token t)
{
	RIL_CardStatus_v6 *card = NULL;

	getCardStatus(&card);
	if (card->num_applications) {
		card->num_applications = 1;
		card->cdma_subscription_app_index = card->ims_subscription_app_index = -1;
	}
	RIL_onRequestComplete(t, RIL_E_SUCCESS, card, sizeof(*card));
	freeCardStatus(card);
}

/* +COPS: (state,"long","short","number",kind),(...),,(modes),(formats) */
static void search_networks(RIL_Token t)
{
	static const char *const states[] = { "unknown", "available", "current", "forbidden" };
	char *found[4 * 32], *line, *end;
	ATResponse *answer = NULL;
	int count = 0, i, state;

	if (at_send_command_singleline("AT+COPS=?", "+COPS:", &answer) || !answer->success) {
		RIL_onRequestComplete(t, RIL_E_GENERIC_FAILURE, NULL, 0);
		at_response_free(answer);
		return;
	}
	line = answer->p_intermediates->line;
	while (count < 32 && (line = strchr(line, '(')) && (end = strchr(++line, ')'))) {
		char **entry = found + 4 * count;

		*end = '\0';
		if (!strchr(line, '"')) /* the modes at the end */
			break;
		if (!at_tok_nextint(&line, &state) && !at_tok_nextstr(&line, &entry[0]) && !at_tok_nextstr(&line, &entry[1]) &&
		    !at_tok_nextstr(&line, &entry[2])) {
			entry[3] = (char *)states[state > 0 && state < 4 ? state : 0];
			for (i = 0; i < count && strcmp(found[4 * i + 2], entry[2]); i++)
				;
			if (i == count) /* the same network on GSM and UMTS counts once */
				count++;
			else if (state == 2)
				found[4 * i + 3] = entry[3];
		}
		line = end + 1;
	}
	RIL_onRequestComplete(t, RIL_E_SUCCESS, found, 4 * count * sizeof(*found));
	at_response_free(answer);
}

static void choose_network(const char *number, RIL_Token t)
{
	ATResponse *answer = NULL;
	char command[40];
	bool good;

	snprintf(command, sizeof(command), "AT+COPS=1,2,\"%.6s\"", number);
	good = !at_send_command(command, &answer) && answer->success;
	at_response_free(answer);
	RIL_onRequestComplete(t, good ? RIL_E_SUCCESS : RIL_E_ILLEGAL_SIM_OR_ME, NULL, 0);
}

static int network_type = PREF_NET_TYPE_GSM_WCDMA;

static void set_network_type(int type, RIL_Token t)
{
	/* MediaTek's own command: 0 GSM, 1 UMTS, 2 both */
	const char *command = type == PREF_NET_TYPE_GSM_ONLY ? "AT+ERAT=0" : type == PREF_NET_TYPE_WCDMA ? "AT+ERAT=1" : "AT+ERAT=2";
	ATResponse *answer = NULL;
	bool good;

	if (type > PREF_NET_TYPE_GSM_WCDMA_AUTO) {
		RIL_onRequestComplete(t, RIL_E_MODE_NOT_SUPPORTED, NULL, 0);
		return;
	}
	good = !at_send_command(command, &answer) && answer->success;
	if (good)
		network_type = type;
	at_response_free(answer);
	RIL_onRequestComplete(t, good ? RIL_E_SUCCESS : RIL_E_GENERIC_FAILURE, NULL, 0);
}

static void baseband_version(RIL_Token t)
{
	ATResponse *answer = NULL;
	char *line, *version = NULL;

	if (!at_send_command_singleline("AT+CGMR", "+CGMR:", &answer) && answer->success) {
		line = answer->p_intermediates->line;
		if (!at_tok_start(&line))
			version = line + strspn(line, " ");
	}
	RIL_onRequestComplete(t, version ? RIL_E_SUCCESS : RIL_E_GENERIC_FAILURE, version, version ? sizeof(char *) : 0);
	at_response_free(answer);
}

static void identity(RIL_Token t)
{
	char *fields[4] = { NULL, "00", NULL, NULL };
	ATResponse *answer = NULL;

	if (!at_send_command_numeric("AT+CGSN", &answer) && answer->success)
		fields[0] = answer->p_intermediates->line;
	RIL_onRequestComplete(t, fields[0] ? RIL_E_SUCCESS : RIL_E_GENERIC_FAILURE, fields[0] ? fields : NULL,
			      fields[0] ? sizeof(fields) : 0);
	at_response_free(answer);
}

/*
 * Mobile data: the commands and their order are those of the library in this tablet's Android 4.2. Connection 1, 2
 * or 3 arrives in the kernel as the network interface ccmni0, 1 or 2. IPv4 only.
 */
#define CONNECTIONS 3
#define ALREADY_OFF 0x1009
static struct {
	bool on;
	char name[IFNAMSIZ], address[INET_ADDRSTRLEN], dns[4 * INET_ADDRSTRLEN];
} data[CONNECTIONS];
static pthread_mutex_t data_lock = PTHREAD_MUTEX_INITIALIZER;
static int data_cause = PDP_FAIL_ERROR_UNSPECIFIED;

static bool is_address(const char *text)
{
	struct in_addr a;

	return inet_pton(AF_INET, text, &a) == 1 && a.s_addr != INADDR_ANY;
}

static bool set_address(int fd, unsigned long what, struct ifreq *r, const char *address)
{
	struct sockaddr_in *a = (struct sockaddr_in *)&r->ifr_addr;

	memset(a, 0, sizeof(*a));
	a->sin_family = AF_INET;
	return inet_pton(AF_INET, address, &a->sin_addr) == 1 && !ioctl(fd, what, r);
}

/* Android adds the routes; NULL turns the interface off */
static bool set_interface(const char *name, const char *address)
{
	struct ifreq r;
	bool good;
	int fd = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);

	if (fd < 0)
		return false;
	memset(&r, 0, sizeof(r));
	strlcpy(r.ifr_name, name, sizeof(r.ifr_name));
	good = !ioctl(fd, SIOCGIFFLAGS, &r);
	r.ifr_flags = address ? r.ifr_flags | IFF_UP : r.ifr_flags & ~IFF_UP;
	good = good && !ioctl(fd, SIOCSIFFLAGS, &r) && set_address(fd, SIOCSIFADDR, &r, address ? address : "0.0.0.0");
	if (good && address)
		good = set_address(fd, SIOCSIFNETMASK, &r, "255.255.255.255");
	close(fd);
	return good;
}

static void describe(int i, RIL_Data_Call_Response_v11 *r)
{
	memset(r, 0, sizeof(*r));
	r->suggestedRetryTime = -1;
	r->cid = i + 1;
	r->active = 2;
	r->type = "IP";
	r->ifname = data[i].name;
	r->addresses = data[i].address;
	r->dnses = data[i].dns;
	r->gateways = "0.0.0.0"; /* Android's word for: straight into the interface */
	r->pcscf = "";
	r->mtu = 1500;
}

/* t is NULL when Android didn't ask */
static void data_list(RIL_Token t)
{
	RIL_Data_Call_Response_v11 list[CONNECTIONS];
	int i, count = 0;

	for (i = 0; i < CONNECTIONS; i++)
		if (data[i].on)
			describe(i, &list[count++]);
	if (t)
		RIL_onRequestComplete(t, RIL_E_SUCCESS, list, count * sizeof(*list));
	else
		RIL_onUnsolicitedResponse(RIL_UNSOL_DATA_CALL_LIST_CHANGED, list, count * sizeof(*list));
}

static void data_off(int i)
{
	if (data[i].on)
		set_interface(data[i].name, NULL);
	data[i].on = false;
}

/* the network may have ended a connection */
static void check_data(void *unused)
{
	ATResponse *answer = NULL;
	ATLine *entry;
	char *line;
	int cid, on;

	pthread_mutex_lock(&data_lock);
	if (!at_send_command_multiline("AT+CGACT?", "+CGACT:", &answer) && answer->success)
		for (entry = answer->p_intermediates; entry; entry = entry->p_next) {
			line = entry->line;
			if (!at_tok_start(&line) && !at_tok_nextint(&line, &cid) && !at_tok_nextint(&line, &on) && !on &&
			    cid >= 1 && cid <= CONNECTIONS)
				data_off(cid - 1);
		}
	at_response_free(answer);
	data_list(NULL);
	pthread_mutex_unlock(&data_lock);
}

static bool tell(const char *command)
{
	ATResponse *answer = NULL;
	bool good = !at_send_command(command, &answer) && answer->success;

	at_response_free(answer);
	return good;
}

static bool attached(void)
{
	ATResponse *answer = NULL;
	char *line;
	int state = 0;

	if (!at_send_command_singleline("AT+CGATT?", "+CGATT:", &answer) && answer->success) {
		line = answer->p_intermediates->line;
		if (at_tok_start(&line) || at_tok_nextint(&line, &state))
			state = 0;
	}
	at_response_free(answer);
	return state == 1 || tell("AT+CGATT=1");
}

static bool activate(int cid)
{
	ATResponse *answer = NULL;
	char command[24];
	bool good;
	int error;

	snprintf(command, sizeof(command), "AT+CGACT=1,%d", cid);
	good = !at_send_command(command, &answer) && answer->success;
	if (!good && answer) {
		error = at_get_cme_error(answer);
		if (error > 0xc00 && error <= 0xc70) /* the network's reason, in the numbers Android uses too */
			data_cause = error - 0xc00;
		else if (error >= 132 && error <= 134) /* not supported, not subscribed, out of order */
			data_cause = error - 100;
		else if (error == 149) /* wrong user or password */
			data_cause = PDP_FAIL_USER_AUTHENTICATION;
	}
	at_response_free(answer);
	return good;
}

static bool ask_address(int i)
{
	ATResponse *answer = NULL;
	char command[24], *line, *address;
	bool good = false;
	int cid;

	snprintf(command, sizeof(command), "AT+CGPADDR=%d", i + 1);
	if (!at_send_command_singleline(command, "+CGPADDR:", &answer) && answer->success) {
		line = answer->p_intermediates->line;
		good = !at_tok_start(&line) && !at_tok_nextint(&line, &cid) && cid == i + 1 && !at_tok_nextstr(&line, &address) &&
		       is_address(address);
		if (good)
			strlcpy(data[i].address, address, sizeof(data[i].address));
	}
	at_response_free(answer);
	return good;
}

static void ask_dns(int i)
{
	ATResponse *answer = NULL;
	ATLine *entry;
	char *line, *address;
	int cid;

	data[i].dns[0] = '\0';
	if (!at_send_command_multiline("AT+CGPRCO?", "+CGPRCO:", &answer) && answer->success)
		for (entry = answer->p_intermediates; entry; entry = entry->p_next) {
			line = entry->line;
			if (at_tok_start(&line) || at_tok_nextint(&line, &cid) || cid != i + 1)
				continue;
			while (at_tok_hasmore(&line) && !at_tok_nextstr(&line, &address))
				if (is_address(address) && strlen(data[i].dns) + strlen(address) + 2 < sizeof(data[i].dns)) {
					if (data[i].dns[0])
						strlcat(data[i].dns, " ", sizeof(data[i].dns));
					strlcat(data[i].dns, address, sizeof(data[i].dns));
				}
		}
	at_response_free(answer);
}

static bool connect_data(int i, const char *apn, const char *user, const char *password, int auth)
{
	/* none, PAP, CHAP, any of them, in this modem's numbers */
	static const int modes[] = { 2, 0, 1, 3 };
	char command[400];
	const int cid = i + 1;

	/* a quote or a new line would start another command */
	if (strpbrk(apn, "\"\r\n\032") || strpbrk(user, "\"\r\n\032") || strpbrk(password, "\"\r\n\032") ||
	    strlen(apn) > 100 || strlen(user) > 100 || strlen(password) > 100 || !attached())
		return false;
	snprintf(command, sizeof(command), "AT+CGDCONT=%d,\"IP\",\"%s\",,0,0", cid, apn);
	if (!tell(command))
		return false;
	tell("AT+CGEREP=1,0");
	if (auth < 0 || auth > 3)
		snprintf(command, sizeof(command), "AT+CGPRCO=%d,\"\",\"\",\"\",\"\",0,1", cid);
	else
		snprintf(command, sizeof(command), "AT+CGPRCO=%d,\"%s\",\"%s\",\"\",\"\",%d,1", cid, user, password, modes[auth]);
	tell(command);
	tell("AT+EGTYPE=3");
	if (!tell("AT+EGTYPE=1") || !activate(cid))
		return false;
	snprintf(data[i].name, sizeof(data[i].name), "ccmni%d", i);
	if (ask_address(i)) {
		ask_dns(i);
		snprintf(command, sizeof(command), "AT+CGDATA=\"M-UPS\",%d,%d", cid, i + 1);
		at_send_command(command, NULL); /* no more is needed: the line stays free for commands */
		if (set_interface(data[i].name, data[i].address))
			return true;
		RLOGE("%s can't be set up: %s", data[i].name, strerror(errno));
	}
	snprintf(command, sizeof(command), "AT+CGACT=0,%d", cid);
	tell(command);
	return false;
}

/* technology, profile, APN, user, password, authentication, protocol */
static void set_up_data(const char **ask, size_t size, RIL_Token t)
{
	RIL_Data_Call_Response_v11 answer;
	int i = 0;

	if (size < 6 * sizeof(*ask) || !ask[2]) {
		RIL_onRequestComplete(t, RIL_E_INVALID_ARGUMENTS, NULL, 0);
		return;
	}
	pthread_mutex_lock(&data_lock);
	while (i < CONNECTIONS && data[i].on)
		i++;
	data_cause = PDP_FAIL_ERROR_UNSPECIFIED;
	if (i < CONNECTIONS)
		data[i].on = connect_data(i, ask[2], ask[3] ? ask[3] : "", ask[4] ? ask[4] : "", ask[5] ? atoi(ask[5]) : 0);
	if (i < CONNECTIONS && data[i].on) {
		describe(i, &answer);
	} else {
		memset(&answer, 0, sizeof(answer));
		answer.status = data_cause;
		answer.suggestedRetryTime = answer.cid = -1;
		answer.type = answer.ifname = answer.addresses = answer.dnses = answer.gateways = answer.pcscf = "";
	}
	RIL_onRequestComplete(t, RIL_E_SUCCESS, &answer, sizeof(answer));
	pthread_mutex_unlock(&data_lock);
}

static void end_data(const char **ask, RIL_Token t)
{
	ATResponse *answer = NULL;
	char command[24];
	int cid = ask && ask[0] ? atoi(ask[0]) : 0;
	bool good;

	if (cid < 1 || cid > CONNECTIONS) {
		RIL_onRequestComplete(t, RIL_E_INVALID_ARGUMENTS, NULL, 0);
		return;
	}
	pthread_mutex_lock(&data_lock);
	snprintf(command, sizeof(command), "AT+CGACT=0,%d", cid);
	good = !data[cid - 1].on || (!at_send_command(command, &answer) && (answer->success || at_get_cme_error(answer) == ALREADY_OFF));
	at_response_free(answer);
	if (good)
		data_off(cid - 1);
	RIL_onRequestComplete(t, good ? RIL_E_SUCCESS : RIL_E_GENERIC_FAILURE, NULL, 0);
	pthread_mutex_unlock(&data_lock);
}

static void request(int what, void *ask, size_t size, RIL_Token t)
{
	bool on = sState == RADIO_STATE_ON;
	int i;

	switch (what) {
	case RIL_REQUEST_GET_SIM_STATUS:
		return card_status(t);
	case RIL_REQUEST_RADIO_POWER:
		onRequest(what, ask, size, t);
		if (!on && sState == RADIO_STATE_ON)
			wait_for_sim((void *)60);
		if (sState != RADIO_STATE_ON) {
			pthread_mutex_lock(&data_lock);
			for (i = 0; i < CONNECTIONS; i++)
				data_off(i);
			pthread_mutex_unlock(&data_lock);
		}
		return;
	case RIL_REQUEST_BASEBAND_VERSION:
		if (sState != RADIO_STATE_UNAVAILABLE)
			return baseband_version(t);
		break;
	case RIL_REQUEST_DEVICE_IDENTITY:
		if (sState != RADIO_STATE_UNAVAILABLE)
			return identity(t);
		break;
	case RIL_REQUEST_SIGNAL_STRENGTH:
		if (on)
			return signal_strength(t);
		break;
	case RIL_REQUEST_VOICE_REGISTRATION_STATE:
	case RIL_REQUEST_DATA_REGISTRATION_STATE:
		if (on)
			return registration(what, t);
		break;
	case RIL_REQUEST_SET_PREFERRED_NETWORK_TYPE:
		if (on)
			return set_network_type(*(int *)ask, t);
		break;
	case RIL_REQUEST_GET_PREFERRED_NETWORK_TYPE:
		return RIL_onRequestComplete(t, RIL_E_SUCCESS, &network_type, sizeof(network_type));
	case RIL_REQUEST_SET_NETWORK_SELECTION_AUTOMATIC: /* the reference library forgets to answer */
		if (on) {
			at_send_command("AT+COPS=0", NULL);
			return RIL_onRequestComplete(t, RIL_E_SUCCESS, NULL, 0);
		}
		break;
	case RIL_REQUEST_QUERY_AVAILABLE_NETWORKS:
		if (on)
			return search_networks(t);
		break;
	case RIL_REQUEST_SET_NETWORK_SELECTION_MANUAL:
		if (on && ask)
			return choose_network(ask, t);
		break;
	case RIL_REQUEST_GET_CURRENT_CALLS:
		if (on && !everything)
			return RIL_onRequestComplete(t, RIL_E_SUCCESS, NULL, 0);
		break;
	case RIL_REQUEST_DATA_CALL_LIST:
		pthread_mutex_lock(&data_lock);
		data_list(t);
		pthread_mutex_unlock(&data_lock);
		return;
	case RIL_REQUEST_SETUP_DATA_CALL:
		if (!everything)
			return RIL_onRequestComplete(t, RIL_E_REQUEST_NOT_SUPPORTED, NULL, 0);
		if (on)
			return set_up_data(ask, size, t);
		break;
	case RIL_REQUEST_DEACTIVATE_DATA_CALL:
		if (on)
			return end_data(ask, t);
		break;
	case RIL_REQUEST_LAST_DATA_CALL_FAIL_CAUSE:
		return RIL_onRequestComplete(t, RIL_E_SUCCESS, &data_cause, sizeof(data_cause));
	case RIL_REQUEST_GET_CELL_INFO_LIST: /* the reference library makes one up */
		return RIL_onRequestComplete(t, RIL_E_REQUEST_NOT_SUPPORTED, NULL, 0);
	}
	onRequest(what, ask, size, t);
}

__attribute__((visibility("default"))) const RIL_RadioFunctions *RIL_Init(const struct RIL_Env *env, int argc, char **argv)
{
	static RIL_RadioFunctions mine;
	char mode[PROP_VALUE_MAX] = "";

	__system_property_get("iball.modem.mode", mode);
	everything = !strcmp(mode, "all");
	RLOGI("mode: %s", everything ? "all" : "signal");
	mine = s_callbacks;
	mine.onRequest = request;
	return reference_init(env, argc, argv) ? &mine : NULL;
}
