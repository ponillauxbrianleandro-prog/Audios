def ed(p, a, b, n=1):
    s = open(p, encoding='utf-8').read()
    assert s.count(a) == n, (p, a, s.count(a))
    open(p, 'w', encoding='utf-8').write(s.replace(a, b))
p = 'kernel_ai/server/app.py'
ed(p, '    # ------------------------------------------------------------------ interfaz estática\n', '''    async def research_reject(request):
        from ..research import investigate as INV
        body = await _body_json(request)
        url = str(body.get("page_url") or "")[:2000]
        if not url.startswith("https://"):
            return _json({"error": "Falta el enlace (https) del resultado a rechazar."}, 400)
        return _json({"rechazados": len(await run_in_threadpool(INV.rechazar, ws.home, url))})

    # ------------------------------------------------------------------ interfaz estática
''')
ed(p, 'Route("/api/research/roblox", G(research_cached)),', 'Route("/api/research/roblox", G(research_cached)),\n        Route("/api/research/reject", G(research_reject), methods=["POST"]),')
p = 'kernel_ai/ui/js/views/characters.js'
ed(p, '''        h("ul", { class: "small" }, (inv.lines || []).slice(0, 6).map((l) => h("li", null, String(l))))));''', '''        h("ul", { class: "small" }, (inv.lines || []).map((l) => h("li", null, String(l)))), findingsList(inv.findings || [])));''')
s = open(p, encoding='utf-8').read()
i = s.index('  function repJob(seq) {')
s = s[:i] + '''  // cada hallazgo con su enlace, idioma y licencia; «no es esto» lo saca de las próximas búsquedas
  function findingsList(findings) {
    return h("ul", { class: "small research-findings" }, findings.map((f) => {
      const no = h("button", { class: "btn sm research-reject", type: "button", onClick: async () => {
        try { await post("/api/research/reject", { page_url: f.page_url }); no.disabled = true; no.textContent = t("char.research_rejected"); } catch (e) { toast(errText(e), "bad"); }
      } }, t("char.research_reject"));
      return h("li", null, h("a", { href: f.page_url, target: "_blank", rel: "noopener noreferrer" }, f.title || f.page_url),
        ` · ${f.source} · ${f.license}${f.query_lang ? ` · ${f.query_lang}` : ""} `, no);
    }));
  }
''' + s[i:]
open(p, 'w', encoding='utf-8').write(s)
ed('kernel_ai/ui/js/lang/es.js', '  "char.research": "Investigación de esta réplica",\n', '  "char.research": "Investigación de esta réplica",\n  "char.research_reject": "No es esto",\n  "char.research_rejected": "Rechazado: no vuelve",\n')
s = open('kernel_ai/ui/js/lang/en.js', encoding='utf-8').read()
i = s.index('  "char.research":'); j = s.index('\n', i) + 1
open('kernel_ai/ui/js/lang/en.js', 'w', encoding='utf-8').write(s[:j] + '  "char.research_reject": "Not this",\n  "char.research_rejected": "Rejected: it will not come back",\n' + s[j:])
