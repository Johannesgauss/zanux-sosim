#include "sched/contract/sim.h"

int pick_cfs(struct task* t, uint32_t n, int cur, uint32_t now, uint32_t q){
        (void) now;
        (void) q;
        int best = -1;
        if (cur >= 0 && (uint32_t)cur < n && t[cur].state == TASK_RUNNING)
                best = cur;
        for (uint32_t i = 0; i < n; i++) {
                if (t[i].state == TASK_READY || t[i].state == TASK_RUNNING){

                        if (best < 0 || t[i].vruntime  < t[best].vruntime)
                                best = (int)i;
                }
        }
        return best;
}


