/* Runs src/smooth.c on the computer, with a small stand-in for the UI library: two objects in one list. */
#include <assert.h>
#include <math.h>
#include <string.h>

#include "../src/smooth.c"

typedef struct {
    float matrix[8], colour[8];
} Look;

static _Alignas(8) char objects[2][0x200], owner[0x200], movie[0x300];
static Look looks[2], picture[2], place;
static float target[2]; /* where the next frame of the timeline puts each object; negative: it does not move */
static void *clip[5], *shape[5], *slots[4], *list[2] = {slots, (void *)2};
static int destroyed;

static Look *look(Object *o) { return &looks[(char *)o == objects[1]]; }
static const float *shape_matrix(Object *o) { return look(o)->matrix; }
const float *InteractiveMatrix(Object *o) { return look(o)->matrix; }
static void put_matrix(Object *o, const float *m) { memcpy(look(o)->matrix, m, sizeof place.matrix); }
const float *GetColour(Object *o) { return look(o)->colour; }
void SetColour(Object *o, const float *c) { memcpy(look(o)->colour, c, sizeof place.colour); }
void Release(Object *o) { FIELD(o, 8, u32)--; }
u64 FindDepth(void *l, u32 depth) { return (void)l, depth; }
void MoveObject(void *l, void *w, const void *p) { looks[FIELD(p, 0x4c, u32)] = place, (void)l, (void)w; }
void Capture(void *m, u32 changed) { memcpy(picture, looks, sizeof looks), (void)m, (void)changed; }
void Destroy(void *m) { destroyed++, (void)m; }

void AdvanceFrame(void *m, float fraction, u32 next) {
    for (u32 i = 0; i < 2 && next; i++) {
        char tag[0x60] = {0};
        if (target[i] < 0) continue;
        FIELD(tag, 0x4c, u32) = i;
        place = looks[i];
        place.matrix[3] = target[i];
        place.colour[3] = target[i] / 1000;
        smooth_move(list, owner, tag);
    }
    (void)m, (void)fraction;
}

static void tick(float first, float second) {
    target[0] = first;
    target[1] = second;
    smooth_advance(movie, 0, 1);
}

static float seen(int i, float part) {
    FIELD(movie, 0x270, float) = part / 30;
    FIELD(movie, 0x274, float) = 1.0f / 30;
    smooth_capture(movie, 1);
    return roundf(picture[i].matrix[3]);
}

int main(void) {
    clip[3] = (void *)InteractiveMatrix;
    shape[3] = (void *)shape_matrix;
    clip[4] = shape[4] = (void *)put_matrix;
    for (u32 i = 0; i < 2; i++) {
        FIELD(objects[i], 0, void *) = i ? shape : clip;
        FIELD(objects[i], 8, u32) = 1;
        FIELD(objects[i], 0x2c, u32) = i;
        FIELD(objects[i], 0x48, void *) = objects;
        slots[i * 2] = objects[i];
        looks[i].matrix[0] = looks[i].matrix[5] = 1;
    }
    FIELD(objects[1], 0x80, void *) = objects; /* a shape is smaller than a clip: this is another object */
    FIELD(owner, 0x11c, u32) = 5;

    tick(100, 5000);
    assert(seen(0, 0.5f) == 50 && roundf(picture[0].colour[3] * 1000) == 50);
    assert(looks[0].matrix[3] == 100 && looks[0].colour[3] == 0.1f); /* scripts see the real place */
    assert(seen(1, 0.5f) == 5000);                                  /* a long step from a standstill is a jump */
    assert(seen(0, 1) == 100);
    tick(2100, 5000);
    assert(seen(0, 0.25f) == 600); /* a long step in the middle of a movement is not */
    tick(2100, 5040);
    assert(seen(1, 0.5f) == 5020);
    looks[0].matrix[3] = 7;        /* a script puts it somewhere else */
    assert(seen(0, 0.5f) == 7 && looks[0].matrix[3] == 7);
    tick(107, -1);
    assert(seen(0, 0) == 7);
    FIELD(objects[0], 0x88, u8) = 0x20; /* it left the screen */
    assert(seen(0, 0.5f) == 107);
    FIELD(objects[0], 0x88, u8) = 0;
    FIELD(owner, 0x11c, u32) = 0; /* the timeline starts again */
    tick(207, -1);
    assert(seen(0, 0) == 207);
    FIELD(owner, 0x11c, u32) = 5;
    tick(250, -1);
    smooth_destroy(movie);
    assert(destroyed == 1 && FIELD(objects[0], 8, u32) == 1 && FIELD(objects[1], 8, u32) == 1);
}
