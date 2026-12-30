# Request for this chat

## Handoff note from the previous chat (written by Claude, not by the user)
- Repository `ponillauxbrianleandro-prog/Audios`, branch `claude/exciting-hamilton-ib6z2g`. Everything done in the previous chat is committed and pushed there. Keep working on that branch. Do not open a pull request unless asked.
- Start with `traspaso/KERNEL_0.6.md`: state of the work, how to run it, what is still missing, known traps, and two places where this request clashes with what is built or with `CLAUDE.md` (deal with them in your plan).
- Then read, completely, before you plan:
  - `kernel/docs/especificaciones/03_PEDIDO_2026-12-30.md`: the user's original Spanish words for this request.
  - `kernel/docs/especificaciones/04_…` to `09_…`: the texts the user pasted with this request, copied byte for byte. Treat them exactly as if the user had pasted them into this message. They are requirements, not background. (They travel as files because together they are about 230,000 characters, too much to send between chats.)
  - Still in force from the previous chat: `00_PEDIDO.md`, `01_MOTOR_CREATIVO.md`, `02_PRODUCCION_VISUAL.md` and the approved plan `traspaso/kernel-0.6/PLAN_APROBADO.md`.

## The request (the user's words, put into natural English by intent)
Carry everything over from the previous chat and keep improving the whole application.

**1. Learn how games work, then make one of your own.** I want it to learn game mechanics, and lots of other things, on its own, until it really knows how to make games of this kind. Then it should put everything it has learned to use and create a completely new game, with an excellent, really good design that is its own.

**2. Godot is not optional.** None of our most powerful settings are optional either. The only optional things should be extra improvements from outside Godot and outside the features we have already added: things that only run on a computer, such as an even more powerful rendering process or an even more powerful Blender process. That does not mean cutting back or putting limits on what we already have. It means you download much more advanced systems from GitHub, and those are the optional ones. The user can turn them on or not, at their own risk: the game will probably work, but they will have no choice but to move it to a computer to test it. Otherwise they cannot test it, and they would have to publish it without knowing what the hell happened to it.

**3. Search and the AI's dictionary need real improvement.** It learns almost no words. It just ignores them or swaps them for other ones, which it must not do: it has to look them up, understand them and learn them. And the dictionary has to be much bigger from the very start. How can it not know what "pants" means? From day one it needs an enormous number of words already learned. After that it can learn many more for particular games. It does not need to know the name of every muscle in the body, for example, to make an anatomy game: it learns them at that moment, uses them for that game, and maybe keeps whatever could be useful for later ones. That is important: the AI has to recognise which information, words and things could be useful for future games, things the user might ask for in later deliveries.

**4. The texts that come with this request** (files 04 to 09) describe the new improvements and the new systems.

## How to work
- Plan mode on: plan first, then build.
- Whenever something gets rejected, have the application's own engine fix it. Otherwise, stop everything and tell me: say exactly what the problem was, at the end of your message, before you stop.
- But if what is needed is to use one of the engine's systems, which we have to go through constantly with every update anyway, you have my permission to do it at any time. No need to keep checking.
- You can verify it each time I want to update the system, and take the chance to use all the parts of the engine. Quite a few days have passed, so do that now.
- About updates: they update it all the time, so I am going to update it again. Once you are in the new chat, send me another message.
- Answer me in Rioplatense Spanish (voseo).

## Still in force from earlier in this project
- Do not condense or drop anything from the documents; no artificial limits.
- "100 %" means every check in green; nothing is delivered otherwise.
- The APK is sent only once, at the very end, complete, after green CI and a verified hash.
- I am a perfectionist: finished results, not demos.
