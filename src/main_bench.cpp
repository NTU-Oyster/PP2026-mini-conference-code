// RQ1/RQ2: strong-scaling runs. One CSV row per search.
#include <algorithm>
#include <cstdio>
#include <random>
#include <string>
#include <vector>

#include "game/state_io.hpp"
#include "search/runner.hpp"
#include "util/cli.hpp"
#include "util/slurm_guard.hpp"

using namespace pm;

int main(int argc, char** argv) {
    Cli cli(argc, argv);
    const auto states = load_states(cli.str("states", "results/states.txt"));
    const int count = static_cast<int>(cli.num("count", 100));
    const int rep0 = static_cast<int>(cli.num("rep-begin", 0));
    const int rep1 = static_cast<int>(cli.num("rep-end", 5));
    // The experiment uses `count` states spread over the set; [sb, se) is one shard.
    const int sb = static_cast<int>(cli.num("begin", 0));
    const int se = std::min(count, static_cast<int>(cli.num("end", 1e9)));
    SearchConfig cfg;
    cfg.ucb_c = cli.num("c", cfg.ucb_c);
    cfg.virtual_loss = cli.num("vl", cfg.virtual_loss);
    cfg.playouts = static_cast<int>(cli.num("playouts", 1));
    std::vector<int> threads;
    for (auto& t : cli.list("threads", "1,2,4,8,16")) threads.push_back(std::stoi(t));
    const auto budgets = cli.list("budgets", "100000");
    // --closed-loop 1: nodes also keyed by the public cards. The tree then grows with the
    // budget, so the node pool is sized for the largest budget (and the warm-up).
    cfg.closed_loop = cli.num("closed-loop", 0) != 0;
    if (cfg.closed_loop) {
        double nmax = 100000;
        for (auto& b : budgets) nmax = std::max(nmax, std::stod(b));
        const int pm = *std::max_element(threads.begin(), threads.end());
        cfg.pool_nodes = static_cast<uint32_t>(2 * nmax + 64.0 * pm + 1024);
    }
    // --pool-nodes: override the per-tree node pool (the PM_NODE_ALIGN=4096 build needs a
    // small one: an open-loop search never holds more than about 11k nodes).
    if (cli.num("pool-nodes", 0) > 0) cfg.pool_nodes = static_cast<uint32_t>(cli.num("pool-nodes", 0));
    const bool shuffle = cli.num("shuffle", 0) != 0;
    const auto schemes = cli.list(
        "schemes", "serial,tree:F64_LOCK,tree:F64_CAS,tree:F32_CAS,tree:FIX64,tree:BF16_CAS,root,pimc");
    FILE* out = std::fopen(cli.str("out", "/dev/stdout").c_str(), "w");
    if (!out) return std::perror("out"), 1;
    std::fprintf(out, "scheme,format,threads,budget,state_id,seed,wall_time_s,rollouts_per_s,"
                      "cas_retries,lock_waits,node_count,bytes_per_node,updates,lost_expansions,"
                      "playouts,street,atomics,closed_loop\n");

    const int pmax = *std::max_element(threads.begin(), threads.end());
    Runner runner(cfg, pmax);
    const auto split = [](const std::string& x) {
        const auto k = x.find(':');
        return k == std::string::npos ? std::make_pair(x, std::string("F64_PLAIN"))
                                      : std::make_pair(x.substr(0, k), x.substr(k + 1));
    };
    const size_t step = std::max<size_t>(1, states.size() / count);
    // Warm-up: touch every tree and start the thread team before timing anything.
    for (auto& sc : schemes)
        runner.run(split(sc).first, split(sc).second, states[0].state, 100000, pmax, 1);

    for (int rep = rep0; rep < rep1; ++rep)
        for (int i = sb; i < se; ++i) {
            const auto& d = states[(i * step + i % 4) % states.size()];
            const uint64_t seed = 1000 + static_cast<uint64_t>(rep);
            // Configurations of one state run back to back, so slow drift in clock
            // frequency or background load is shared by all of them. With --shuffle 1
            // their order is also random (seeded by state and repetition), so no scheme
            // always runs right after another one.
            struct Job { std::string budget, scheme, format; int p; };
            std::vector<Job> jobs;
            for (auto& b : budgets)
                for (auto& sc : schemes) {
                    const auto [scheme, format] = split(sc);
                    for (int p : threads) {
                        if (scheme == "serial" && p != threads[0]) continue;
                        jobs.push_back({b, scheme, format, p});
                    }
                }
            if (shuffle) {
                std::mt19937_64 g(0x9e3779b97f4a7c15ULL * (static_cast<uint64_t>(rep) + 1) +
                                  static_cast<uint64_t>(d.id));
                std::shuffle(jobs.begin(), jobs.end(), g);
            }
            for (const auto& j : jobs) {
                const int p = j.p;
                const auto budget = static_cast<uint64_t>(std::stod(j.budget));
                const auto r = runner.run(j.scheme, j.format, d.state, budget, p, seed);
                std::fprintf(out, "%s,%s,%d,%lu,%d,%lu,%.9f,%.1f,%lu,%lu,%lu,%zu,%lu,%lu,%d,%d,%lu,%d\n",
                             j.scheme.c_str(), j.format.c_str(), j.scheme == "serial" ? 1 : p,
                             budget, d.id, seed, r.wall_s,
                             static_cast<double>(budget) * cfg.playouts / r.wall_s,
                             r.counters.cas_retries, r.counters.lock_waits,
                             r.counters.nodes, r.bytes_per_node, r.counters.updates,
                             r.counters.lost_expansions, cfg.playouts,
                             int(d.state.street), r.counters.atomics, int(cfg.closed_loop));
            }
            std::fflush(out);
        }
    std::fclose(out);
}
