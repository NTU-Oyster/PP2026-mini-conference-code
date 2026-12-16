// Where do the updates go? After a PACK64 (+ write combining) search, walk the tree and
// print, per level (1 = children of the root), the number of nodes, their total visits and
// the visits of the most visited node. Every visit is one descent update plus one result
// update of that node, so visits per level is the share of the shared updates that
// combining the top D levels takes off the shared tree. Analysis only (not timed).
//
// Output, one row per (state, D, level):
//   state_id,street,combine_depth,level,nodes,visits,max_visits,wall_time_s
#include <algorithm>
#include <cstdio>
#include <string>

#include "game/state_io.hpp"
#include "search/search.hpp"
#include "util/cli.hpp"
#include "util/slurm_guard.hpp"

using namespace pm;

int main(int argc, char** argv) {
    Cli cli(argc, argv);
    const auto states = load_states(cli.str("states", "results/states.txt"));
    const int count = static_cast<int>(cli.num("count", 100));
    const int n_states = static_cast<int>(cli.num("states-used", 50));
    const int p = static_cast<int>(cli.num("threads", 8));
    const auto budget = static_cast<uint64_t>(cli.num("budget", 1e6));
    const auto depths = cli.list("depths", "0,1,2,3,4,5,6");
    SearchConfig cfg;
    cfg.ucb_c = cli.num("c", cfg.ucb_c);
    cfg.playouts = static_cast<int>(cli.num("playouts", 1));
    FILE* out = std::fopen(cli.str("out", "/dev/stdout").c_str(), "w");
    if (!out) return std::perror("out"), 1;
    std::fprintf(out, "state_id,street,combine_depth,level,nodes,visits,max_visits,wall_time_s\n");

    Tree<Hulh, Pack64> tree(cfg);
    const size_t step = std::max<size_t>(1, states.size() / count);
    for (int i = 0; i < n_states; ++i) {
        const auto& d = states[(i * step + i % 4) % states.size()];  // as main_bench
        for (const auto& ds : depths) {
            tree.set_combine(std::stoi(ds), 64);
            const auto r = tree_search(tree, d.state, d.state.player(), budget, p, 1000);
            const auto prof = tree.depth_profile();
            for (size_t l = 0; l < prof.size(); ++l)
                std::fprintf(out, "%d,%d,%s,%zu,%lu,%lu,%lu,%.6f\n", d.id, int(d.state.street),
                             ds.c_str(), l + 1, prof[l][0], prof[l][1], prof[l][2], r.wall_s);
        }
        std::fflush(out);
    }
    std::fclose(out);
}
