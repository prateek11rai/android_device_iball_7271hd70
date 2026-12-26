/*
 * libmodem-ril.so: connects Android's phone service to this chip's modem.
 *
 * It is Google's reference library (Apache 2.0, fetched by rom/inputs/prepare.sh) with
 * what this modem does differently, and with a gate in front of the modem.
 *
 * iball.modem.mode says what may pass: "all", or "signal" for SIM, network and signal
 * strength only. Then calls, SMS and packet data are refused here, whatever Android asks.
 * Mobile data isn't written yet and is refused in both.
 *
 * Copyright 2026 The android_device_iball_7271hd70 authors. SPDX-License-Identifier: Apache-2.0
 */
#include <limits.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <sys/system_properties.h>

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

static void request(int what, void *data, size_t size, RIL_Token t)
{
	bool on = sState == RADIO_STATE_ON;

	switch (what) {
	case RIL_REQUEST_GET_SIM_STATUS:
		return card_status(t);
	case RIL_REQUEST_RADIO_POWER:
		onRequest(what, data, size, t);
		if (!on && sState == RADIO_STATE_ON)
			wait_for_sim((void *)60);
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
			return set_network_type(*(int *)data, t);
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
		if (on && data)
			return choose_network(data, t);
		break;
	case RIL_REQUEST_GET_CURRENT_CALLS:
		if (on && !everything)
			return RIL_onRequestComplete(t, RIL_E_SUCCESS, NULL, 0);
		break;
	case RIL_REQUEST_DATA_CALL_LIST:
		return RIL_onRequestComplete(t, RIL_E_SUCCESS, NULL, 0);
	case RIL_REQUEST_SETUP_DATA_CALL:   /* not written yet */
	case RIL_REQUEST_GET_CELL_INFO_LIST: /* the reference library makes one up */
		return RIL_onRequestComplete(t, RIL_E_REQUEST_NOT_SUPPORTED, NULL, 0);
	}
	onRequest(what, data, size, t);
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
