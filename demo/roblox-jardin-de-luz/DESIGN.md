# Jardín de Luz — diseño a partir de la investigación

Generado por Kernel. Resume qué se observó en los juegos más jugados de Roblox (solo mecánicas, vía las APIs públicas de lectura) y qué hizo este juego con eso.

## Qué se investigó

- 25 juegos de los listados «top» (sin anuncios) · 2026-12-22T00:57:24Z
- Tipo de dato: **estimación** (etiquetas por léxico sobre nombre, descripción y género públicos)
- Cobertura del juego sobre los patrones frecuentes: **55 %** (implementado = 100 %, parcial = 50 %)

## Decisiones

| Patrón | Frecuencia | Estado | Qué se hizo | Dónde y qué lo prueba |
|---|---|---|---|---|
| genre:simulator | 52 % | implementado | Bucle de simulador: recoger → vender → mejorar → renacer, con números que crecen de forma exponencial. | `Economy`, `Game` · pruebas: `logic_test`, `game_test`, `balance_test` |
| genre:pets_collect | 36 % | implementado | Compañeros («wisps») de 8 especies × 6 rarezas, dibujados con piezas y distintos en cada juego; se consiguen en huevos y se fusionan. | `Collection`, `Gacha`, `WispModel` · pruebas: `logic_test`, `content_test` |
| loop:hatch_open | 25 % | implementado | Cuatro huevos (uno por zona) y uno de gemas, con probabilidades en una tabla, garantía («piedad») y un huevo gratis de bienvenida. | `Gacha` · pruebas: `logic_test`, `content_test`, `client_test` |
| loop:farm_idle | 21 % | implementado | Los compañeros equipados producen monedas solos y se cobran ganancias sin conexión (con tope y rendimiento parcial). | `Economy`, `Game` · pruebas: `game_test`, `server_test` |
| genre:fighting_pvp | 20 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| genre:roleplay | 20 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| loop:trade | 17 % | no implementado | No implementado: el intercambio entre jugadores necesita confirmación doble, límites y defensa contra estafas; es la función con más riesgo de abuso y no se improvisa. Queda para una segunda versión. |  |
| social:trading_market | 17 % | no implementado | No implementado (ver intercambio). |  |
| social:roleplay_chat | 16 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| economy:codes | 13 % | implementado | Códigos canjeables una vez por jugador, con vencimiento opcional. | `Codes` · pruebas: `logic_test`, `client_test` |
| genre:rpg_adventure | 13 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| genre:survival | 12 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| social:friends_coop | 9 % | parcial | Hay cooperación pasiva: lo que recogen todos en el servidor llena una baliza que da suerte a todos. No hay equipos, grupos ni misiones en conjunto. | `Events`, `Game` · pruebas: `logic_test`, `game_test` |
| session:offline_progress | 9 % | implementado | Ganancias sin conexión al volver. | `Economy`, `Game` · pruebas: `server_test`, `game_test` |
| loop:upgrade | 8 % | implementado | Cinco mejoras (bolsa, velocidad, imán, valor, suerte) con costo creciente y tope. | `Economy`, `Game` · pruebas: `logic_test`, `game_test`, `client_test` |
| economy:limited_events | 8 % | implementado | Evento por reloj (mismo en todos los servidores) con más valor y más motas, y baliza comunitaria. | `Events` · pruebas: `logic_test`, `game_test` |
| genre:shooter | 8 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| loop:craft | 8 % | implementado | Fusión: 3 compañeros iguales dan uno de nivel superior. | `Collection` · pruebas: `logic_test`, `client_test` |
| loop:fight_enemies | 8 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| genre:fashion_social | 8 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |
| social:clans_groups | 5 % | no implementado | No implementado: los clanes necesitan servicios propios (listas, roles, moderación). |  |
| economy:gems_premium | 4 % | no implementado | Las gemas existen y se ganan jugando, pero no hay compras con Robux ni pases de pago: es una decisión comercial del dueño y se configura en el Creator Hub. |  |
| loop:build_decorate | 4 % | no implementado | No implementado: construcción libre o decoración de terrenos no forma parte del arquetipo coleccionista. |  |
| economy:boosts_luck | 4 % | implementado | Suerte que sube la probabilidad de rarezas altas: mejora permanente, premio de código y beneficio del servidor. | `Economy`, `Gacha`, `Events` · pruebas: `logic_test`, `game_test` |
| loop:unlock | 4 % | implementado | Cuatro zonas que se abren con monedas y renacimientos, cada una con más valor por mota. | `Zones`, `Game` · pruebas: `logic_test`, `game_test`, `balance_test` |
| session:daily_rewards | 4 % | implementado | Premio diario con racha (día UTC): reclamar días seguidos la sube, faltar uno la reinicia. | `Daily` · pruebas: `logic_test`, `client_test` |
| session:rounds | 4 % | fuera del arquetipo | Fuera del arquetipo: este generador produce juegos de recolección y progreso, no de este género. |  |

## Combinaciones frecuentes

- genre:simulator + genre:pets_collect — 32 %
- loop:trade + social:trading_market — 17 %
- genre:pets_collect + loop:hatch_open — 17 %
- genre:simulator + genre:roleplay — 16 %
- genre:simulator + social:roleplay_chat — 16 %
- genre:roleplay + social:roleplay_chat — 16 %

## Qué es original

Nada de este juego se copia de otro: nombres, mundo, compañeros, interfaz, números y código salen de la especificación (semilla y paleta) y se generan en el proyecto. De la investigación solo se usan convenciones de género —bucles y economías que ningún estudio posee—, nunca textos, imágenes, modelos ni código ajenos.

## Límites

- Las etiquetas salen de nombre, descripción y género públicos con un léxico: es una estimación, no el diseño real de cada juego.
- La popularidad es una foto del momento de la consulta.
- Que un patrón sea frecuente no prueba que haga divertido a un juego: la diversión y la retención solo se miden con jugadores reales.
- El equilibrio de la economía está modelado con un jugador-robot (pruebas `balance_test`), no medido con personas.
