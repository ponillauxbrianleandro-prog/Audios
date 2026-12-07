/* skia-python enlaza contra libEGL.so.1, que no existe en este contenedor.
 * El render por CPU nunca la usa: este stub solo satisface al enlazador. */
#include <stddef.h>
void *eglGetCurrentDisplay(void) { return NULL; }
void *eglGetProcAddress(const char *n) { (void)n; return NULL; }
const char *eglQueryString(void *d, int n) { (void)d; (void)n; return ""; }
