// Contended-update microbenchmark: p threads repeatedly update ONE shared cache line
// with the same read-modify-write each node-statistics format uses, separated by a
// fixed amount of private work. It isolates the cost of the update itself from the
// search (no tree, no rollouts), as hardware evidence for the cost ordering.
//
//   lock      TTAS spinlock around a double add (as F64_LOCK)
//   cas_f64   compare_exchange_weak loop on atomic<double> (as F64_CAS)
//   cas_f32   the same on atomic<float> (as F32_CAS)
//   faa       one fetch_add on atomic<int64_t> (as FIX64's reward cell, and as PACK64)
//   faa2      two fetch_adds on two words of the same line (as FIX64's visit + reward)
//   private   faa, but every thread on its own line (no sharing: the uncontended floor)
//
// One "update" is one call of the operation (faa2: both adds). Output, one CSV row per
// run: op,threads,work_ns,rep,wall_s,updates,updates_per_s,ns_per_update,fail_rate.
// ns_per_update = wall * threads / updates - work_ns: the time a thread spends in the
// update beyond its private work. fail_rate = failed CAS or contended lock / updates.
#include <immintrin.h>
#include <omp.h>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "util/cli.hpp"
#include "util/slurm_guard.hpp"
#include "util/timer.hpp"

using namespace pm;

namespace {

constexpr auto kRelaxed = std::memory_order_relaxed;

struct alignas(64) Line {
    std::atomic<uint32_t> held{0};
    std::atomic<double> f64{0};
    std::atomic<float> f32{0};
    std::atomic<int64_t> a{0};
    std::atomic<int64_t> b{0};
};
static_assert(sizeof(Line) == 64);

// Private work: a dependent chain the compiler cannot remove; k iterations.
inline void spin(uint64_t k) {
    uint64_t x = k;
    for (uint64_t i = 0; i < k; ++i) asm volatile("" : "+r"(x));
}

double spin_ns_per_iter() {
    const uint64_t k = 50'000'000;
    double best = 1e9;
    for (int r = 0; r < 5; ++r) {
        const double t0 = now_s();
        spin(k);
        best = std::min(best, (now_s() - t0) * 1e9 / static_cast<double>(k));
    }
    return best;
}

struct Result {
    double wall = 0;
    uint64_t updates = 0, fails = 0;
};

template <class Op>
Result run(int p, uint64_t per_thread, uint64_t spin_k, Op op) {
    std::vector<uint64_t> fails(p * 8, 0);  // one 64-byte slot per thread
    double t0 = 0, t1 = 0;
#pragma omp parallel num_threads(p)
    {
        const int t = omp_get_thread_num();
        uint64_t f = 0;
#pragma omp barrier
#pragma omp single
        t0 = now_s();
        for (uint64_t i = 0; i < per_thread; ++i) {
            f += op(t);
            spin(spin_k);
        }
#pragma omp barrier
#pragma omp single
        t1 = now_s();
        fails[t * 8] = f;
    }
    Result r;
    r.wall = t1 - t0;
    r.updates = per_thread * static_cast<uint64_t>(p);
    for (int t = 0; t < p; ++t) r.fails += fails[t * 8];
    return r;
}

}  // namespace

int main(int argc, char** argv) {
    Cli cli(argc, argv);
    std::vector<int> threads;
    for (auto& t : cli.list("threads", "1,2,4,8,16")) threads.push_back(std::stoi(t));
    std::vector<double> works;
    for (auto& w : cli.list("work", "0,100,250,1500")) works.push_back(std::stod(w));
    const auto ops = cli.list("ops", "lock,cas_f64,cas_f32,faa,faa2,private");
    const int reps = static_cast<int>(cli.num("reps", 5));
    const double seconds = cli.num("seconds", 0.1);  // target length of one run
    FILE* out = std::fopen(cli.str("out", "/dev/stdout").c_str(), "w");
    if (!out) return std::perror("out"), 1;

    const double ns_iter = spin_ns_per_iter();
    std::fprintf(stderr, "spin: %.3f ns per iteration\n", ns_iter);
    std::fprintf(out, "op,threads,work_ns,rep,wall_s,updates,updates_per_s,ns_per_update,fail_rate\n");

    const int pmax = *std::max_element(threads.begin(), threads.end());
    auto shared = std::make_unique<Line>();
    auto own = std::make_unique<Line[]>(pmax);

    for (int rep = 0; rep < reps; ++rep)
        for (double work : works)
            for (int p : threads)
                for (const auto& name : ops) {
                    const auto k = static_cast<uint64_t>(work / ns_iter + 0.5);
                    // About `seconds` of single-thread work in total, split over the threads
                    // (so a fully serialised run also takes about `seconds`).
                    const auto per = std::max<uint64_t>(
                        20000, static_cast<uint64_t>(seconds * 1e9 / (work + 20.0) / p));
                    Line& L = *shared;
                    // Fresh values for every run: a float sum that grew across runs would
                    // stop changing (x + 0.25 == x from 2^22 on), and a CAS that writes back
                    // an unchanged value can never fail, hiding the contention.
                    L.held.store(0, kRelaxed);
                    L.f64.store(0, kRelaxed);
                    L.f32.store(0, kRelaxed);
                    L.a.store(0, kRelaxed);
                    L.b.store(0, kRelaxed);
                    for (int t = 0; t < pmax; ++t) own[t].a.store(0, kRelaxed);
                    Result r;
                    if (name == "lock")
                        r = run(p, per, k, [&](int) -> uint64_t {
                            uint64_t w = 0;
                            if (L.held.exchange(1, std::memory_order_acquire)) {
                                w = 1;
                                do {
                                    while (L.held.load(kRelaxed)) _mm_pause();
                                } while (L.held.exchange(1, std::memory_order_acquire));
                            }
                            L.f64.store(L.f64.load(kRelaxed) + 0.25, kRelaxed);
                            L.held.store(0, std::memory_order_release);
                            return w;
                        });
                    else if (name == "cas_f64")
                        r = run(p, per, k, [&](int) -> uint64_t {
                            uint64_t f = 0;
                            double o = L.f64.load(kRelaxed);
                            while (!L.f64.compare_exchange_weak(o, o + 0.25, kRelaxed, kRelaxed)) ++f;
                            return f;
                        });
                    else if (name == "cas_f32")
                        r = run(p, per, k, [&](int) -> uint64_t {
                            uint64_t f = 0;
                            float o = L.f32.load(kRelaxed);
                            while (!L.f32.compare_exchange_weak(o, o + 0.25f, kRelaxed, kRelaxed)) ++f;
                            return f;
                        });
                    else if (name == "faa")
                        r = run(p, per, k, [&](int) -> uint64_t {
                            L.a.fetch_add(3, kRelaxed);
                            return 0;
                        });
                    else if (name == "faa2")
                        r = run(p, per, k, [&](int) -> uint64_t {
                            L.a.fetch_add(1, kRelaxed);
                            L.b.fetch_add(3, kRelaxed);
                            return 0;
                        });
                    else if (name == "private")
                        r = run(p, per, k, [&](int t) -> uint64_t {
                            own[t].a.fetch_add(3, kRelaxed);
                            return 0;
                        });
                    else
                        return std::fprintf(stderr, "unknown op %s\n", name.c_str()), 1;
                    const double ups = static_cast<double>(r.updates) / r.wall;
                    const double nsu = r.wall * 1e9 * p / static_cast<double>(r.updates) - work;
                    std::fprintf(out, "%s,%d,%g,%d,%.6f,%lu,%.1f,%.2f,%.5f\n", name.c_str(), p, work,
                                 rep, r.wall, r.updates, ups, nsu,
                                 static_cast<double>(r.fails) / static_cast<double>(r.updates));
                    std::fflush(out);
                }
    std::fclose(out);
}
