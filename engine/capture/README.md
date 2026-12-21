# capture — captura y cinematografía
Se hace con `engine godot shot|movie` (`core/kengine/godot.py`): capturas con xvfb + llvmpipe y tomas con Movie Maker (cuadros + `frame.wav`, ensamblado con ffmpeg).
- Resolución y autoloads de medición se inyectan con un `override.cfg` temporal (no se toca el proyecto).
- Revisión visual: `engine inspect multiview GLB SALIDA/ --mode beauty|clay|silhouette|normals` y `engine inspect compare A B --sheet`.
