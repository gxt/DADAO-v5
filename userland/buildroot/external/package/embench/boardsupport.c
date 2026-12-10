/* Linux board support for the Embench support/main.c harness
 * (m23-userland-002).  The harness only requires the three hooks; the
 * markers make a run self-describing on the console.  Correctness is decided
 * by the benchmark's own verify_benchmark(): main() returns !correct.
 */
#include <stdio.h>

void
initialise_board (void)
{
  printf ("[board:init]\n");
}

void __attribute__ ((noinline))
start_trigger (void)
{
  printf ("[board:start]\n");
}

void __attribute__ ((noinline))
stop_trigger (void)
{
  printf ("[board:stop]\n");
}
