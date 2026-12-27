/* The Amber Argonaut: navigation, Pantheon search, YouTube facade, timeline, interactive genealogy. No dependencies. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // mobile navigation
  var tog = $(".nav-toggle"), nav = $("#site-nav");
  if (tog && nav) {
    tog.addEventListener("click", function () {
      var open = tog.getAttribute("aria-expanded") === "true";
      tog.setAttribute("aria-expanded", String(!open));
      nav.classList.toggle("open", !open);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("open")) { nav.classList.remove("open"); tog.setAttribute("aria-expanded", "false"); tog.focus(); }
    });
  }

  // YouTube: nothing loads from YouTube until the visitor presses play
  $$(".yt-facade").forEach(function (b) {
    b.addEventListener("click", function () {
      var id = b.getAttribute("data-yt");
      var w = document.createElement("div");
      w.className = "yt-frame";
      w.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + encodeURIComponent(id) +
        '?autoplay=1&rel=0&modestbranding=1" title="' + (b.getAttribute("aria-label") || "Episode") +
        '" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen loading="lazy"></iframe>';
      b.replaceWith(w);
    });
  });

  // Pantheon search and filters
  var q = $("#pan-q");
  if (q) {
    var items = $$(".pan-group li"), groups = $$(".pan-group"), chips = $$(".chip"), count = $(".pan-count"), filter = "all";
    var norm = function (s) { return (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); };
    var apply = function () {
      var t = norm(q.value.trim()), shown = 0;
      groups.forEach(function (g) {
        var gid = g.getAttribute("data-group"), any = 0;
        $$("li", g).forEach(function (li) {
          var ok = (filter === "all" || filter === gid) && (!t || norm(li.getAttribute("data-search")).indexOf(t) > -1);
          li.hidden = !ok; if (ok) { any++; shown++; }
        });
        g.hidden = !any;
      });
      count.textContent = shown === items.length ? items.length + " entries" : shown + " of " + items.length + " entries";
    };
    q.addEventListener("input", apply);
    chips.forEach(function (c) {
      c.addEventListener("click", function () {
        filter = c.getAttribute("data-filter");
        chips.forEach(function (x) { x.setAttribute("aria-pressed", String(x === c)); });
        apply();
      });
    });
    var hash = (location.hash || "").slice(1);
    if (hash) { var c0 = chips.filter(function (c) { return c.getAttribute("data-filter") === hash; })[0]; if (c0) c0.click(); }
    apply();
  }

  // Timeline: expand all
  var ex = $("#expand-all");
  if (ex) ex.addEventListener("click", function () {
    var ds = $$(".timeline details"), open = ds.some(function (d) { return !d.open; });
    ds.forEach(function (d) { d.open = open; });
    ex.textContent = open ? "Collapse all" : "Expand all";
  });

  // Genealogy
  var host = $("#tree"), dataEl = $("#tree-data");
  if (host && dataEl) {
    var data = JSON.parse(dataEl.textContent), nodes = data.nodes, byId = {};
    nodes.forEach(function (n) { byId[n.id] = n; n.kids = []; });
    nodes.forEach(function (n) { n.parents = n.parents.filter(function (p) { return byId[p]; }); n.parents.forEach(function (p) { byId[p].kids.push(n.id); }); });
    var gen = function (n) { if (n.g !== undefined) return n.g; n.g = 0; n.g = n.parents.length ? 1 + Math.max.apply(null, n.parents.map(function (p) { return gen(byId[p]); })) : 0; return n.g; };
    nodes.forEach(gen);
    var rows = [];
    nodes.forEach(function (n) { (rows[n.g] = rows[n.g] || []).push(n); });
    // order each row by the position of its parents in the row above (keeps families together)
    rows.forEach(function (row, gi) {
      if (!gi) return;
      row.forEach(function (n, i) { n.ord = n.parents.length ? Math.min.apply(null, n.parents.map(function (p) { return byId[p].x0 !== undefined ? byId[p].x0 : 0; })) * 100 + Math.max.apply(null, n.parents.map(function (p) { return byId[p].x0 || 0; })) + i / 1000 : i; });
      row.sort(function (a, b) { return a.ord - b.ord; });
      row.forEach(function (n, i) { n.x0 = i; });
    });
    rows[0].forEach(function (n, i) { n.x0 = i; });
    var NW = 118, RH = 190, PADX = 110, PADY = 40;
    var maxw = Math.max.apply(null, rows.map(function (r) { return r.length; }));
    var W = PADX + maxw * NW + 40, H = PADY + rows.length * RH;
    rows.forEach(function (row, gi) {
      var off = PADX + (maxw - row.length) * NW / 2;
      row.forEach(function (n, i) { n.x = off + i * NW + NW / 2; n.y = PADY + gi * RH + 44; });
    });
    var canvas = document.createElement("div");
    canvas.className = "tree-canvas"; canvas.style.width = W + "px"; canvas.style.height = H + "px";
    var svgNS = "http://www.w3.org/2000/svg", svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("width", W); svg.setAttribute("height", H); svg.setAttribute("aria-hidden", "true");
    canvas.appendChild(svg);
    var labels = ["The first powers", "Children of Chaos and Earth", "Titans and their kin", "Olympians and their kin", "Children of the Olympians", "Heroes and later generations"];
    rows.forEach(function (r, gi) { var l = document.createElement("div"); l.className = "gen-label"; l.style.top = (PADY + gi * RH - 18) + "px"; l.textContent = labels[gi] || ("Generation " + (gi + 1)); canvas.appendChild(l); });
    var edges = [];
    var line = function (a, b, cls) {
      var p = document.createElementNS(svgNS, "path"), y1 = a.y + 40, y2 = b.y - 40, my = (y1 + y2) / 2;
      p.setAttribute("d", "M" + a.x + "," + y1 + " C" + a.x + "," + my + " " + b.x + "," + my + " " + b.x + "," + y2);
      if (cls) p.setAttribute("class", cls);
      svg.appendChild(p); edges.push({ el: p, from: a.id, to: b.id, variant: cls === "variant" });
      return p;
    };
    // one visible line per child, from the nearest parent; the other parent's line appears when the family is selected
    nodes.forEach(function (n) {
      var near = n.parents.slice().sort(function (a, b) { return byId[b].g - byId[a].g; })[0];
      n.parents.forEach(function (p) { line(byId[p], n, p === near ? "" : "second"); });
    });
    var variantEls = [];
    (data.variants || []).forEach(function (v) {
      v.parents.forEach(function (p) { if (byId[p] && byId[v.child]) { var el = line(byId[p], byId[v.child], "variant"); el.style.display = "none"; variantEls.push(el); } });
    });
    var panel = $("#tree-panel");
    nodes.forEach(function (n) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "node"; b.id = "n-" + n.id; b.setAttribute("data-group", n.group);
      b.style.left = (n.x - 52) + "px"; b.style.top = (n.y - 40) + "px";
      b.innerHTML = '<span class="ring">' + (n.img ? '<img src="' + n.img + '" alt="" loading="lazy">' : "") + '</span><span class="nm">' + n.name + "</span>";
      b.setAttribute("aria-label", n.name + ". " + n.epithet);
      b.addEventListener("click", function (e) { e.stopPropagation(); select(n.id, true); });
      n.el = b; canvas.appendChild(b);
    });
    host.appendChild(canvas);
    var related = function (id) {
      var set = {}; set[id] = 1;
      var up = function (x) { byId[x].parents.forEach(function (p) { if (!set[p]) { set[p] = 1; up(p); } }); };
      var down = function (x) { byId[x].kids.forEach(function (k) { if (!set[k]) { set[k] = 1; down(k); } }); };
      up(id); down(id); return set;
    };
    var select = function (id, scroll) {
      var set = related(id), n = byId[id];
      canvas.classList.add("dim");
      nodes.forEach(function (m) { m.el.classList.toggle("hl", !!set[m.id]); m.el.classList.toggle("sel", m.id === id); });
      edges.forEach(function (e) { e.el.classList.toggle("hl", !!(set[e.from] && set[e.to])); });
      var names = function (ids) { return ids.map(function (x) { return byId[x].name; }).join(", ") || "none in the tree"; };
      panel.innerHTML = "<h2>" + n.name + "</h2><p>" + n.epithet + "</p><p class='small'>Parents: " + names(n.parents) + " · Children: " + names(n.kids) +
        "</p><p><a href='" + n.href + "'>Read the entry</a></p>";
      if (scroll) {   // centre the figure inside the tree box only (scrollIntoView would also move the page)
        host.scrollLeft = n.el.offsetLeft + n.el.offsetWidth / 2 - host.clientWidth / 2;
        host.scrollTop = n.el.offsetTop + n.el.offsetHeight / 2 - host.clientHeight / 2;
      }
      history.replaceState(null, "", "#" + id);
    };
    host.addEventListener("click", function () { canvas.classList.remove("dim"); nodes.forEach(function (m) { m.el.classList.remove("hl", "sel"); }); edges.forEach(function (e) { e.el.classList.remove("hl"); }); });
    $("#show-variants").addEventListener("change", function (e) { variantEls.forEach(function (el) { el.style.display = e.target.checked ? "" : "none"; }); });
    var find = $("#tree-find");
    find.addEventListener("change", function () { var t = find.value.toLowerCase(); var m = nodes.filter(function (n) { return n.name.toLowerCase().indexOf(t) > -1; })[0]; if (m) select(m.id, true); });
    // drag to pan
    var drag = null;
    host.addEventListener("pointerdown", function (e) { if (e.target.closest(".node")) return; drag = { x: e.clientX, y: e.clientY, l: host.scrollLeft, t: host.scrollTop }; host.style.cursor = "grabbing"; });
    window.addEventListener("pointerup", function () { drag = null; host.style.cursor = ""; });
    host.addEventListener("pointermove", function (e) { if (!drag) return; host.scrollLeft = drag.l - (e.clientX - drag.x); host.scrollTop = drag.t - (e.clientY - drag.y); });
    var start = (location.hash || "").slice(1);
    if (byId[start]) select(start, true); else host.scrollLeft = (W - host.clientWidth) / 2;
  }
})();
