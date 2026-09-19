/* Lightweight expandable-tab component for the static command-centre frontend.
   It mirrors the interaction of the supplied React component without requiring
   React, Tailwind, TypeScript, or a separate build system. */
(function () {
  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  window.createExpandableTabs = function createExpandableTabs(target, items, options) {
    if (!target || !Array.isArray(items)) return null;
    var config = options || {};
    var activeId = null;
    target.classList.add("expandable-tabs");
    target.setAttribute("aria-label", config.label || "Command shortcuts");

    function render() {
      var active = items.find(function (item) { return item.id === activeId; });
      target.innerHTML =
        '<div class="expandable-tabs-panel"' + (active ? "" : " hidden") + '>' +
          (active ? '<div class="expandable-tabs-content">' + active.content + "</div>" : "") +
        "</div>" +
        '<div class="expandable-tabs-bar" role="tablist">' +
          items.map(function (item) {
            var selected = item.id === activeId;
            return '<button class="expandable-tab' + (selected ? " active" : "") + '" role="tab" aria-selected="' + selected + '" aria-label="' + esc(item.label) + '" data-tab="' + esc(item.id) + '"><span class="expandable-tab-icon">' + item.icon + '</span><span class="expandable-tab-label">' + esc(item.label) + "</span></button>";
          }).join("") +
        "</div>";
      target.querySelectorAll("[data-tab]").forEach(function (button) {
        button.addEventListener("click", function () {
          var next = button.dataset.tab;
          activeId = activeId === next ? null : next;
          render();
        });
      });
    }

    function closeOnOutside(event) {
      if (!target.contains(event.target)) {
        activeId = null;
        render();
      }
    }
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && activeId) {
        activeId = null;
        render();
      }
    });
    render();
    return { close: function () { activeId = null; render(); } };
  };
})();
