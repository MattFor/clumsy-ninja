/*
 * The movements that are drawn into the UI files advance 30 times per second. This code shows them at each frame of
 * the game: while the UI library takes a picture of the menus, each object that moved in the last frame of its timeline
 * stands between its last two places. After the picture it is back at its real place, so no script sees another one.
 *
 * The engine functions below are at fixed places in libClumsyNinja.so 1.33.5 (arm64); smooth.ld names them.
 */
typedef unsigned char u8;
typedef unsigned u32;
typedef unsigned long u64;

typedef struct Object {
    void **methods;
} Object;

#define FIELD(object, offset, type) (*(type *)((char *)(object) + (offset)))

extern void MoveObject(void *list, void *owner, const void *place); /* DisplayList::MoveDisplayObject */
extern u64 FindDepth(void *list, u32 depth);
extern const float *GetColour(Object *);
extern void SetColour(Object *, const float *);
extern void Release(Object *);
extern const float *InteractiveMatrix(Object *); /* InteractiveObject::GetMatrix, a clip or a text; a shape has another */
extern void AdvanceFrame(void *movie, float fraction, u32 next); /* MovieImpl::AdvanceFrame */
extern void Capture(void *movie, u32 changed);                   /* MovieImpl::Capture */
extern void Destroy(void *movie);                                /* MovieImpl::~MovieImpl */

#define MOST 192
#define PIXEL 20 /* the UI library counts in twips */

typedef struct {
    Object *object;
    void *movie;
    u8 moves, fades, shown;
    float from[8], to[8], old_colour[8], colour[8];
} Movement;

static Movement movements[MOST];
static u32 count;
static Object *earlier[MOST]; /* what moved in the frame before; only compared, an object can be gone */
static u32 earlier_count;
static void *ticking; /* the movie whose timelines advance now */

static const float *matrix(Object *o) { return ((const float *(*)(Object *))o->methods[3])(o); }
static void set_matrix(Object *o, const float *m) { ((void (*)(Object *, const float *))o->methods[4])(o, m); }
static float size(float x) { return x < 0 ? -x : x; }

static void copy(float *to, const float *from) {
    for (int i = 0; i < 8; i++) to[i] = from[i];
}

/* a matrix has two rows of four, and the third column is not used */
static int same(const float *a, const float *b, int unused) {
    for (int i = 0; i < 8; i++)
        if ((i & 3) != unused && a[i] != b[i]) return 0;
    return 1;
}

static void between(float *out, const float *from, const float *to, float part) {
    for (int i = 0; i < 8; i++) out[i] = from[i] + (to[i] - from[i]) * part;
}

/* on the screen, with its matrix in the usual place: not in front of all others, no 3D. A shape ends before 0x80 */
static int plain(Object *o) {
    if (!FIELD(o, 0x48, void *) || FIELD(o, 0x60, void *)) return 0;
    return o->methods[3] != (void *)InteractiveMatrix || (!FIELD(o, 0x80, void *) && !(FIELD(o, 0x88, u8) & 0x20));
}

/* A jump is no movement: a very long step, or a longer one of an object that stood still in the frame before. */
static int jump(Object *o, const float *from, const float *to) {
    float far = 12 * PIXEL, turn = 0.1f;
    for (u32 i = 0; i < earlier_count; i++)
        if (earlier[i] == o) far = 150 * PIXEL, turn = 0.5f;
    if (size(from[3] - to[3]) > far || size(from[7] - to[7]) > far) return 1;
    for (int i = 0; i < 6; i++)
        if ((i & 3) < 2 && size(from[i] - to[i]) > turn) return 1;
    return 0;
}

static void forget(void *movie) {
    u32 kept = 0;
    earlier_count = 0;
    for (u32 i = 0; i < count; i++) {
        if (movements[i].movie == movie) {
            earlier[earlier_count++] = movements[i].object;
            Release(movements[i].object);
        } else {
            if (kept != i) __builtin_memcpy_inline(&movements[kept], &movements[i], sizeof(Movement));
            kept++;
        }
    }
    count = kept;
}

void smooth_move(void *list, void *owner, const void *place) {
    Movement *m = &movements[count];
    Object *o = 0;
    u32 depth = FIELD(place, 0x4c, u32);
    /* frame 0 follows the last frame of a loop: a jump. A script that jumps does it after the timelines */
    if (ticking && count < MOST && FIELD(owner, 0x11c, u32) != 0) {
        u64 i = FindDepth(list, depth);
        if (i < FIELD(list, 8, u64)) o = FIELD(FIELD(list, 0, char *), i * 16, Object *);
        if (o && (FIELD(o, 0x2c, u32) != depth || !plain(o))) o = 0;
    }
    if (o) {
        copy(m->from, matrix(o));
        copy(m->old_colour, GetColour(o));
    }
    MoveObject(list, owner, place);
    if (!o || !plain(o)) return;
    copy(m->to, matrix(o));
    copy(m->colour, GetColour(o));
    m->moves = !same(m->from, m->to, 2) && !jump(o, m->from, m->to);
    m->fades = !same(m->old_colour, m->colour, -1);
    if (same(m->from, m->to, 2) && !m->fades) return;
    m->object = o;
    m->movie = ticking;
    m->shown = 0;
    FIELD(o, 8, u32)++; /* a reference, so that the object lives until forget() */
    count++;
}

void smooth_advance(void *movie, float fraction, u32 next) {
    if (next & 1) {
        forget(movie);
        ticking = movie;
    }
    AdvanceFrame(movie, fraction, next);
    ticking = 0;
}

void smooth_capture(void *movie, u32 changed) {
    float part = FIELD(movie, 0x270, float) / FIELD(movie, 0x274, float);
    float now[8];
    part = part < 0 ? 0 : part > 1 ? 1 : part;
    for (u32 i = 0; i < count; i++) {
        Movement *m = &movements[i];
        Object *o = m->object;
        m->shown = 0;
        if (m->movie != movie || !plain(o)) continue;
        /* a script that gave the object another place in the meantime wins */
        m->moves = m->moves && same(matrix(o), m->to, 2);
        m->fades = m->fades && same(GetColour(o), m->colour, -1);
        if (m->moves) {
            between(now, m->from, m->to, part);
            set_matrix(o, now);
        }
        if (m->fades) {
            between(now, m->old_colour, m->colour, part);
            SetColour(o, now);
        }
        m->shown = 1;
    }
    Capture(movie, changed);
    for (u32 i = 0; i < count; i++) {
        Movement *m = &movements[i];
        if (m->shown && m->moves) set_matrix(m->object, m->to);
        if (m->shown && m->fades) SetColour(m->object, m->colour);
        m->shown = 0;
    }
}

void smooth_destroy(void *movie) {
    forget(movie);
    earlier_count = 0;
    Destroy(movie);
}

#ifdef __aarch64__
/* each hook replaces the first instruction of an engine function: run it here, then the rest of the function */
__asm__("AdvanceFrame: sub sp, sp, #0x70\n b AdvanceFrameRest\n"
        "Capture: sub sp, sp, #0x140\n b CaptureRest\n"
        "Destroy: stp x26, x25, [sp, #-0x50]!\n b DestroyRest\n");
#endif
