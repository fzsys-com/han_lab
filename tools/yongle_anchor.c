/* yongle_anchor.c —— 永乐大典 × 四库全书 8 字片段锚定匹配
 *
 * 归一化文本（汉字-only，UTF-8）已由 tools/yongle_norm.py 生成。
 * 用法：
 *   yongle_anchor index  <siku_files.txt>  <index.bin>
 *   yongle_anchor sort   <index.bin>       <index.sorted.bin>
 *   yongle_anchor query  <index.sorted.bin> <yongle_files.txt> <hits.csv>
 * files.txt：每行一个 .txt 路径（顺序即 file_id）。
 * index 记录：16 字节 {uint64 hash, uint32 file, uint32 pos}，pos 为码点偏移。
 * query 只输出索引中出现 ≤3 次的片段命中（常用字串无锚定价值）。
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

typedef struct { uint64_t h; uint32_t file; uint32_t pos; } Rec;

static char **read_file_list(const char *path, size_t *n_out) {
    FILE *f = fopen(path, "r");
    if (!f) { perror("files"); exit(1); }
    char **list = NULL; size_t n = 0, cap = 0; char buf[4096];
    while (fgets(buf, sizeof buf, f)) {
        size_t L = strlen(buf);
        while (L && (buf[L-1] == '\n' || buf[L-1] == '\r')) buf[--L] = 0;
        if (!L) continue;
        if (n == cap) { cap = cap ? cap * 2 : 1024; list = realloc(list, cap * sizeof *list); }
        list[n++] = strdup(buf);
    }
    fclose(f); *n_out = n; return list;
}

static uint8_t *read_all(const char *path, size_t *len_out) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror("read"); exit(1); }
    fseek(f, 0, SEEK_END); long sz = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *buf = malloc(sz + 1);
    if (fread(buf, 1, sz, f) != (size_t)sz) { perror("fread"); exit(1); }
    fclose(f); buf[sz] = 0; *len_out = sz; return buf;
}

/* UTF-8 解码一个码点，返回字节数；非法字节按 1 字节跳过 */
static int utf8_decode(const uint8_t *p, size_t rem, uint32_t *cp) {
    if (rem == 0) return 0;
    uint8_t c = p[0];
    if (c < 0x80) { *cp = c; return 1; }
    int n = (c & 0xE0) == 0xC0 ? 2 : (c & 0xF0) == 0xE0 ? 3 : (c & 0xF8) == 0xF0 ? 4 : 0;
    if (!n || rem < (size_t)n) return 1;
    uint32_t v = c & (0x7F >> n);
    for (int i = 1; i < n; i++) {
        if ((p[i] & 0xC0) != 0x80) return 1;
        v = (v << 6) | (p[i] & 0x3F);
    }
    *cp = v; return n;
}

static inline uint64_t gram_hash(uint32_t *w, int n) {
    uint64_t h = 1469598103934665603ULL;
    for (int i = 0; i < n; i++) h = (h * 1315423911ULL) + (uint64_t)(w[i] + 1);
    return h;
}

static void do_index(const char *list_path, const char *out_path) {
    size_t nf; char **files = read_file_list(list_path, &nf);
    FILE *out = fopen(out_path, "wb");
    if (!out) { perror("index out"); exit(1); }
    uint32_t ring[8];
    for (size_t fi = 0; fi < nf; fi++) {
        size_t len; uint8_t *buf = read_all(files[fi], &len);
        size_t cp_count = 0; int filled = 0;
        for (size_t i = 0; i < len;) {
            uint32_t cp; int adv = utf8_decode(buf + i, len - i, &cp);
            if (adv <= 0) break;
            i += adv;
            ring[cp_count & 7] = cp;
            if (cp_count >= 7) {
                uint32_t w[8];
                for (int k = 0; k < 8; k++) w[k] = ring[(cp_count + 1 + k) & 7];
                Rec r; r.h = gram_hash(w, 8); r.file = (uint32_t)fi; r.pos = (uint32_t)(cp_count - 7);
                fwrite(&r, sizeof r, 1, out);
            }
            cp_count++; filled = 1; (void)filled;
        }
        free(buf);
        if (fi % 200 == 0) fprintf(stderr, "index %zu/%zu\n", fi, nf);
    }
    fclose(out);
    fprintf(stderr, "indexed %zu files\n", nf);
}

static int rec_cmp(const void *a, const void *b) {
    uint64_t x = ((const Rec *)a)->h, y = ((const Rec *)b)->h;
    return (x > y) - (x < y);
}

static void do_sort(const char *in_path, const char *out_path) {
    struct stat st; if (stat(in_path, &st)) { perror("stat"); exit(1); }
    FILE *f = fopen(in_path, "rb");
    size_t n = st.st_size / sizeof(Rec);
    Rec *arr = malloc(st.st_size);
    if (fread(arr, sizeof(Rec), n, f) != n) { perror("fread"); exit(1); }
    fclose(f);
    fprintf(stderr, "sorting %zu records...\n", n);
    qsort(arr, n, sizeof(Rec), rec_cmp);
    FILE *out = fopen(out_path, "wb");
    fwrite(arr, sizeof(Rec), n, out);
    fclose(out); free(arr);
    fprintf(stderr, "sorted\n");
}

static void do_query(const char *idx_path, const char *list_path, const char *out_path) {
    struct stat st; if (stat(idx_path, &st)) { perror("stat"); exit(1); }
    int fd = open(idx_path, O_RDONLY);
    Rec *idx = mmap(NULL, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
    if (idx == MAP_FAILED) { perror("mmap"); exit(1); }
    size_t n = st.st_size / sizeof(Rec);
    size_t nf; char **files = read_file_list(list_path, &nf);
    FILE *out = fopen(out_path, "w");
    if (!out) { perror("hits out"); exit(1); }
    uint32_t ring[8];
    for (size_t fi = 0; fi < nf; fi++) {
        size_t len; uint8_t *buf = read_all(files[fi], &len);
        size_t cp_count = 0;
        for (size_t i = 0; i < len;) {
            uint32_t cp; int adv = utf8_decode(buf + i, len - i, &cp);
            if (adv <= 0) break;
            i += adv;
            ring[cp_count & 7] = cp;
            if (cp_count >= 7) {
                uint32_t w[8];
                for (int k = 0; k < 8; k++) w[k] = ring[(cp_count + 1 + k) & 7];
                uint64_t h = gram_hash(w, 8);
                size_t lo = 0, hi = n;
                while (lo < hi) { size_t mid = lo + (hi - lo) / 2; if (idx[mid].h < h) lo = mid + 1; else hi = mid; }
                size_t begin = lo;
                while (lo < n && idx[lo].h == h) lo++;
                if (lo - begin >= 1 && lo - begin <= 3) {
                    for (size_t j = begin; j < lo; j++)
                        fprintf(out, "%zu,%u,%u,%u\n", fi, (unsigned)(cp_count - 7),
                                idx[j].file, idx[j].pos);
                }
            }
            cp_count++;
        }
        free(buf);
        if (fi % 100 == 0) fprintf(stderr, "query %zu/%zu\n", fi, nf);
    }
    fclose(out);
    fprintf(stderr, "queried %zu files\n", nf);
}

int main(int argc, char **argv) {
    if (argc < 4 || (strcmp(argv[1], "query") == 0) != (argc == 5)) {
        fprintf(stderr, "usage: %s index|sort a b | %s query index files hits\n", argv[0], argv[0]);
        return 1;
    }
    if (!strcmp(argv[1], "index")) do_index(argv[2], argv[3]);
    else if (!strcmp(argv[1], "sort")) do_sort(argv[2], argv[3]);
    else if (!strcmp(argv[1], "query")) do_query(argv[2], argv[3], argv[4]);
    else { fprintf(stderr, "unknown mode\n"); return 1; }
    return 0;
}
