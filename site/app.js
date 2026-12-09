'use strict';

// The sidebar tabs. One panel is shown at a time, and the pressed tab is the family
// control sheet's own pressed state, so the rail is painted by the same control as the
// rest of the page. No motion: the panel switches in one frame.
(function () {
  var rail = document.querySelector('.rail');
  var panels = Array.prototype.slice.call(document.querySelectorAll('main .panel'));
  if (!rail) return;

  function show(name) {
    panels.forEach(function (panel) {
      if (panel.getAttribute('data-panel') === name) panel.removeAttribute('hidden');
      else panel.setAttribute('hidden', '');
    });
    Array.prototype.forEach.call(rail.querySelectorAll('button[data-panel]'), function (tab) {
      var on = tab.getAttribute('data-panel') === name;
      tab.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  rail.addEventListener('click', function (event) {
    var tab = event.target.closest ? event.target.closest('button[data-panel]') : null;
    if (!tab) return;
    show(tab.getAttribute('data-panel'));
  });

  show('sandbox');

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('sw.js').catch(function () {});
  }
})();
