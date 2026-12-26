// SPDX-License-Identifier: Apache-2.0
/*
 * The chip's GPS library links to curl to fetch satellite forecasts from
 * MediaTek. This stand-in lets it load; every download fails, so GPS finds the
 * satellites by itself and nothing is sent anywhere.
 */
#define EXPORT __attribute__((visibility("default")))

EXPORT void *curl_easy_init(void) { return 0; }
EXPORT int curl_easy_setopt(void *handle, int option, ...) { return 2; }	/* CURLE_FAILED_INIT */
EXPORT int curl_easy_perform(void *handle) { return 2; }
EXPORT void curl_easy_cleanup(void *handle) { }
