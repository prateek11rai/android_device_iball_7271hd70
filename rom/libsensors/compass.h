/* SPDX-License-Identifier: Apache-2.0 */
/*
 * Turns two measured directions into a full magnetic field, for a chip without a third axis.
 *
 * Gravity gives the missing direction: the part of the field along it, V, is the same in every
 * position, and so is the horizontal part, H. Magnets and iron in the tablet shift every reading
 * by the same amount. These four numbers are fitted to readings taken while somebody turns the
 * tablet: with the right ones, all readings have the same H.
 *
 * Plain C without other headers, so that debug/tests/compass_sim.c can test it on a computer.
 */
enum { POINTS = 48, X0 = 0, Y0, H, V, UNKNOWNS };

struct compass_point { float x, y, up[3]; };
struct compass {
	float p[UNKNOWNS];		/* shift of x and y, H, V (positive: down) */
	int good;			/* 0 nothing known, 1 a part of the circle, 2 most of it */
	struct compass_point point[POINTS];
	int points, oldest, strange;
	float last_z;
};

static float absolute(float a) { return a < 0 ? -a : a; }

/* how much longer than H the horizontal field of a reading is */
static float compass_error(const float *p, const struct compass_point *a)
{
	float x = a->x - p[X0], y = a->y - p[Y0], z = (-p[V] - x * a->up[0] - y * a->up[1]) / a->up[2];

	return (x * x + y * y + z * z - p[V] * p[V] - p[H] * p[H]) / (2 * p[H]);
}

/* solves m * x = r, 4 by 4; m is symmetric and positive */
static int solve(float m[UNKNOWNS][UNKNOWNS], float *r)
{
	int i, j, k;

	for (i = 0; i < UNKNOWNS; i++) {
		if (m[i][i] < 1e-9f)
			return 0;
		for (j = i + 1; j < UNKNOWNS; j++) {
			float f = m[j][i] / m[i][i];

			for (k = i; k < UNKNOWNS; k++)
				m[j][k] -= f * m[i][k];
			r[j] -= f * r[i];
		}
	}
	for (i = UNKNOWNS - 1; i >= 0; i--) {
		for (j = i + 1; j < UNKNOWNS; j++)
			r[i] -= m[i][j] * r[j];
		r[i] /= m[i][i];
	}
	return 1;
}

/* damped least squares from the given start; returns the mean square error */
static float compass_descend(const struct compass *c, float *p, float min_h, float max_h)
{
	float damp = 0.1f, best = 1e30f, next[UNKNOWNS];
	int step, i, j, k;

	for (i = 0; i < UNKNOWNS; i++)
		next[i] = p[i];
	for (step = 0; step < 25; step++) {
		float m[UNKNOWNS][UNKNOWNS] = {{0}}, r[UNKNOWNS] = {0}, sum = 0, d[UNKNOWNS], e, t;

		for (i = 0; i < c->points; i++) {
			e = compass_error(next, &c->point[i]);
			sum += e * e / (float)c->points;
		}
		/* readings without tilt say nothing about V: keep it near H then */
		t = 0.02f * (absolute(next[V]) - next[H]);
		sum += t * t;
		if (sum > best) {
			damp *= 5;
		} else {
			if (best - sum < 1e-4f * sum && step > 3)
				damp *= 0.2f, step += 5;
			best = sum;
			damp *= 0.3f;
			for (i = 0; i < UNKNOWNS; i++)
				p[i] = next[i];
		}
		for (i = 0; i < c->points; i++) {
			e = compass_error(p, &c->point[i]);
			for (j = 0; j < UNKNOWNS; j++) {
				float moved[UNKNOWNS] = {p[0], p[1], p[2], p[3]};

				moved[j] += 1;
				d[j] = compass_error(moved, &c->point[i]) - e;
			}
			for (j = 0; j < UNKNOWNS; j++) {
				r[j] -= d[j] * e;
				for (k = 0; k < UNKNOWNS; k++)
					m[j][k] += d[j] * d[k];
			}
		}
		m[V][V] += 0.0004f * (float)c->points;
		r[V] -= 0.0004f * (float)c->points * (p[V] - (p[V] < 0 ? -p[H] : p[H]));
		for (j = 0; j < UNKNOWNS; j++)
			m[j][j] *= 1 + damp;
		if (!solve(m, r))
			break;
		for (j = 0; j < UNKNOWNS; j++)
			next[j] = p[j] + r[j];
		next[H] = next[H] < min_h ? min_h : next[H] > max_h ? max_h : next[H];
	}
	return best;
}

static void compass_fit(struct compass *c, float min_h, float max_h)
{
	float x = 0, y = 0, best = 1e30f, p[UNKNOWNS];
	int i, start, sixth[6] = {0}, seen = 0;

	if (c->points < 8)
		return;
	for (i = 0; i < c->points; i++) {
		x += c->point[i].x / (float)c->points;
		y += c->point[i].y / (float)c->points;
	}
	/* from the last result, and afresh with the field pointing down (north) and up (south) */
	for (start = c->good ? 0 : 1; start < (c->points % 8 ? c->good ? 1 : 3 : 3); start++) {
		float try[UNKNOWNS] = {x, y, 2 * min_h, start == 1 ? 2 * min_h : -2 * min_h}, error;

		if (!start)
			for (i = 0; i < UNKNOWNS; i++)
				try[i] = c->p[i];
		error = compass_descend(c, try, min_h, max_h);
		if (error < best) {
			best = error;
			for (i = 0; i < UNKNOWNS; i++)
				p[i] = try[i];
		}
	}
	if (p[H] <= min_h || p[H] >= max_h || best > 0.006f * p[H] * p[H])
		return;
	for (i = 0; i < c->points; i++) {
		const struct compass_point *a = &c->point[i];

		x = a->x - p[X0] + p[V] * a->up[0];
		y = a->y - p[Y0] + p[V] * a->up[1];
		sixth[(y > 0) * 3 + (x > absolute(y) * 0.577f ? 2 : x < -absolute(y) * 0.577f ? 0 : 1)] = 1;
	}
	for (i = 0; i < 6; i++)
		seen += sixth[i];
	if (seen < 3)
		return;
	c->good = seen > 4 ? 2 : 1;
	for (i = 0; i < UNKNOWNS; i++)
		c->p[i] = p[i];
}

/*
 * One reading: x and y as measured, up = the motion sensor's direction, length 1, steady = it is only gravity.
 * Fills in the field and returns how far it can be trusted, 0 to 3 as Android counts.
 */
static int compass_add(struct compass *c, float x, float y, const float *up, int steady, float min_h, float max_h, float *field)
{
	struct compass_point a = {x, y, {up[0], up[1], up[2]}};
	const float *p = c->p;
	float z, full;
	int i;

	if (steady && up[2] > 0.55f) {
		float apart = 0.3f * (c->good ? p[H] : min_h);

		if (c->good && absolute(compass_error(p, &a)) > 0.5f * p[H]) {
			/* the magnetic surroundings changed: when it stays like that, start again */
			if (++c->strange > 100)
				c->good = c->points = c->oldest = c->strange = 0;
		} else {
			c->strange = 0;
			for (i = 0; i < c->points; i++) {
				const struct compass_point *b = &c->point[i];

				if (absolute(b->x - x) + absolute(b->y - y) + 2 * apart * (absolute(b->up[0] - up[0]) + absolute(b->up[1] - up[1])) < apart)
					break;
			}
			if (i == c->points) {
				i = c->points < POINTS ? c->points++ : c->oldest;
				c->oldest = (i + 1) % POINTS;
				c->point[i] = a;
				compass_fit(c, min_h, max_h);
			}
		}
	}
	x -= p[X0];
	y -= p[Y0];
	if (!c->good) {
		z = 0;
	} else if (absolute(up[2]) > 0.35f) {
		z = (-p[V] - x * up[0] - y * up[1]) / up[2];
	} else {
		/* upright: gravity says nothing about this direction, the strength of the whole field does */
		full = p[H] * p[H] + p[V] * p[V] - x * x - y * y;
		z = full > 0 ? __builtin_sqrtf(full) : 0;
		if (c->last_z < 0)
			z = -z;
	}
	c->last_z = z;
	field[0] = x;
	field[1] = y;
	field[2] = z;
	return c->good ? c->good + 1 : 0;
}
