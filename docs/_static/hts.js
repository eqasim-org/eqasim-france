// Choice of the household travel survey on the pages of the outputs, which
// docs/_ext/reference_generator.py writes: the items of the lineages (eqasim-hts) and the
// rows of the tables (eqasim-hts-row) that do not concern the chosen survey are hidden,
// and the cases that remain are numbered again (eqasim-case-number in eqasim-case), the
// label of a case that remains alone being hidden. The choice is kept from
// page to page. Without this script, everything is shown.
(function () {
  "use strict";
  var KEY = "eqasim-hts";

  function load() {
    try {
      return window.localStorage.getItem(KEY);
    } catch (error) {
      return null;
    }
  }

  function save(value) {
    try {
      window.localStorage.setItem(KEY, value);
    } catch (error) {
      // the choice is then not kept
    }
  }

  // "" stands for all the surveys
  function shown(mark, value) {
    return value === "" || mark.getAttribute("data-hts").split(" ").indexOf(value) >= 0;
  }

  function apply(value) {
    document.querySelectorAll(".eqasim-hts").forEach(function (mark) {
      var item = mark.closest("li") || mark.closest("p"); // a lineage of one item is a paragraph
      if (item) item.classList.toggle("eqasim-hidden", !shown(mark, value));
    });
    document.querySelectorAll(".eqasim-hts-row").forEach(function (mark) {
      var row = mark.closest("tr");
      if (row) row.classList.toggle("eqasim-hidden", !shown(mark, value));
    });

    // The cases that are shown, by group, in the order of the page
    var groups = {};
    document.querySelectorAll(".eqasim-case").forEach(function (span) {
      if (span.parentElement.closest(".eqasim-hidden")) return;
      var group = span.getAttribute("data-case");
      (groups[group] = groups[group] || []).push(span);
    });
    // Only the number changes: the rest of the label tells how the code leads to the case
    Object.keys(groups).forEach(function (group) {
      var spans = groups[group];
      spans.forEach(function (span, i) {
        var text = "case " + (i + 1) + " of " + spans.length;
        var number = span.querySelector(".eqasim-case-number");
        if (number) number.textContent = span.classList.contains("eqasim-case-alone") ? "C" + text.slice(1) : text;
        span.classList.toggle("eqasim-case-hidden", spans.length === 1); // a single case is not numbered
      });
    });
  }

  // The item that the address of the page points to (a "see above" of the lineages):
  // its lineage is opened, and the page goes to it once the items are hidden
  function reveal() {
    var target = window.location.hash && document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
    if (!target) return;
    for (var node = target.parentElement; node; node = node.parentElement) {
      if (node.tagName === "DETAILS") node.open = true;
    }
    target.scrollIntoView();
  }

  window.addEventListener("hashchange", reveal);

  document.addEventListener("DOMContentLoaded", function () {
    var place = document.querySelector(".eqasim-hts-select");
    if (!place) return;
    var values = place.getAttribute("data-values").split(" ");

    var select = document.createElement("select");
    values.concat([""]).forEach(function (value) {
      var option = document.createElement("option");
      option.value = value;
      option.textContent = value || "all surveys";
      select.appendChild(option);
    });
    var stored = load();
    var known = stored !== null && (stored === "" || values.indexOf(stored) >= 0);
    select.value = known ? stored : place.getAttribute("data-default");

    var label = document.createElement("label");
    label.textContent = "Household travel survey (" + place.getAttribute("data-option") + "): ";
    label.appendChild(select);
    place.appendChild(label);

    select.addEventListener("change", function () {
      save(select.value);
      apply(select.value);
    });
    apply(select.value);
    reveal();
  });
})();
