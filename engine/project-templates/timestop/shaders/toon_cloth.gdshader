shader_type spatial;
render_mode cull_back, specular_disabled, shadows_disabled;

// Variante para telas finas (bufanda, faldones): no recibe sombras proyectadas (una cinta de 1 cm se
// autosombrea con el cuerpo y se ve negra) y usa luz envolvente para que de canto no se apague.
#include "res://shaders/toon_core.gdshaderinc"
