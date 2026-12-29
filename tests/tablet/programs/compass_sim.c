// SPDX-License-Identifier: Apache-2.0
/*
 * Tests rom/libsensors/compass.h on a computer: turns a made-up tablet in a made-up field and compares
 * the direction of north with the true one.  cc -O2 -o /tmp/t tests/tablet/programs/compass_sim.c -lm && /tmp/t
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "../../../rom/libsensors/compass.h"

static double noise(double size) { return size * ((double)rand() / RAND_MAX + (double)rand() / RAND_MAX - 1); }

/* the way Android's getRotationMatrix does it: north on the ground, seen from the device */
static double heading(const double *f, const double *u)
{
	double e[3] = {f[1] * u[2] - f[2] * u[1], f[2] * u[0] - f[0] * u[2], f[0] * u[1] - f[1] * u[0]};
	double n[3] = {u[1] * e[2] - u[2] * e[1], u[2] * e[0] - u[0] * e[2], u[0] * e[1] - u[1] * e[0]};

	return atan2(e[1], n[1]);
}

static int run(const char *what, double h, double v, double shift, double limit_flat, double limit_tilted)
{
	struct compass c = {0};
	double worst[2] = {0}, sum[2] = {0};
	int i, k, count[2] = {0}, ok;

	for (i = 0; i < 6000; i++) {
		/* a hand turning the tablet: heading, tilt forward, tilt sideways */
		double a = i * 0.011, p = i < 1500 ? 0.1 * sin(i * 0.05) : 0.8 * sin(i * 0.013), r = i < 1500 ? 0.1 * sin(i * 0.031) : 0.6 * sin(i * 0.0077);
		double world[2][3] = {{h * sin(a), h * cos(a), -v}, {0, 0, 1}}, body[2][3], f[3], u[3];
		float up[3], out[3];

		for (k = 0; k < 2; k++) {
			double *w = world[k], y = w[1] * cos(p) + w[2] * sin(p), z = -w[1] * sin(p) + w[2] * cos(p);

			body[k][0] = w[0] * cos(r) - z * sin(r);
			body[k][1] = y;
			body[k][2] = w[0] * sin(r) + z * cos(r);
		}
		for (k = 0; k < 3; k++)
			u[k] = up[k] = (float)(body[1][k] + noise(0.01));
		int trust = compass_add(&c, (float)(body[0][0] + shift + noise(3)), (float)(body[0][1] - 0.7 * shift + noise(3)), up, 1, 60, 560, out);

		if (i < 1000 || (i > 1500 && i < 2500) || trust < 3)
			continue;
		for (k = 0; k < 3; k++)
			f[k] = out[k];
		double d = fabs(remainder(heading(f, u) - heading(body[0], body[1]), 2 * M_PI)) * 180 / M_PI;
		int tilted = body[1][2] < 0.94;

		worst[tilted] = fmax(worst[tilted], d);
		sum[tilted] += d;
		count[tilted]++;
	}
	ok = count[0] > 300 && count[1] > 1000 && worst[0] < limit_flat && worst[1] < limit_tilted;
	printf("%s  %-34s flat: %.1f degrees off, at most %.1f; tilted: %.1f, at most %.1f; V %.0f of %.0f\n", ok ? "PASS" : "FAIL", what,
	       sum[0] / count[0], worst[0], sum[1] / count[1], worst[1], c.p[V], v);
	return ok;
}

int main(void)
{
	int ok = run("southern India", 222, 40, 0, 6, 12) & run("southern India, magnet inside", 222, 40, 900, 6, 12)
	       & run("northern India", 190, 190, 300, 6, 15) & run("northern Europe", 100, 270, 300, 14, 30) & run("Australia", 140, -290, -500, 12, 25);

	return !ok;
}
