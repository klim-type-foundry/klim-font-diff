// klim-font-diff's UI, for the hinting page and for other pages that want to look
// and work like it, e.g. the other pages of a diff report: the strip that shows
// which font is on, the menus, the titles, the sample text that's as tall in both
// fonts, waterfall sizes typed like print page ranges, and settings kept for the
// session. write_ui_assets() copies this file and klim-font-diff-ui.css next to a
// page. See "Reusing the page's design" in docs/python-api.md.
//
// Everything is on `window.KlimFontDiffUI`. It's part of klim-font-diff's API: a
// change that breaks pages that use it is a breaking change. It's also on
// `window.HintingDiffUI`, its name before the package was renamed from
// hinting-diff, for pages that still use that.
//
// ES5 only, without newer DOM methods (e.g. `replaceChildren()` or `append()`), as
// pages have to work in old browsers too, e.g. Internet Explorer 11, Chrome 49 and
// Firefox 52 on old versions of Windows. tests/test_page.py checks for some of the
// newer syntax and methods.
(function () {
  "use strict";

  var ui = {};

  // The largest size a waterfall's field accepts, by default
  ui.MAX_SIZE = 200;
  // Milliseconds after the last key press in a waterfall's field before the
  // waterfall changes (see sizesField())
  ui.SIZES_DELAY = 400;

  ui.removeChildren = function (element) {
    while (element.firstChild) element.removeChild(element.firstChild);
  };

  // Appended as one fragment, so the page is laid out once
  ui.setChildren = function (element, children) {
    var fragment = document.createDocumentFragment();
    for (var i = 0; i < children.length; i++) fragment.appendChild(children[i]);
    ui.removeChildren(element);
    element.appendChild(fragment);
  };

  ui.setHidden = function (element, hidden) {
    element.hidden = hidden;
    // For browsers that don't hide elements with the `hidden` attribute
    element.style.display = hidden ? "none" : "";
  };

  // The font that isn't `font`, "old" or "new"
  ui.otherFont = function (font) {
    return font === "old" ? "new" : "old";
  };

  // Settings kept for the browser tab's session, as JSON under `key`, so they stay
  // the same when another page is opened in the same tab (e.g. in a report's
  // frame). Storage can be unavailable, e.g. for pages opened from files in some
  // browsers: then loadSettings() returns null, and saveSettings() does nothing.
  ui.loadSettings = function (key) {
    try {
      return JSON.parse(window.sessionStorage.getItem(key));
    } catch (error) {
      return null;
    }
  };

  ui.saveSettings = function (key, settings) {
    try {
      window.sessionStorage.setItem(key, JSON.stringify(settings));
    } catch (error) {
      // As above
    }
  };

  // Sizes as they're given when printing pages: ranges and sizes, separated by
  // commas, e.g. "8-64", "12, 18, 48" or "8-12, 18, 24-30", from 1 to `maxSize`
  // (MAX_SIZE by default). Returns them in order, without repeats, or null if they
  // can't be read.
  ui.parseSizes = function (text, maxSize) {
    var max = maxSize || ui.MAX_SIZE;
    var parts = String(text).split(",");
    var found = {};
    var sizes = [];
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i].replace(/^\s+|\s+$/g, "");
      if (!part) continue;
      var match = /^(\d+)(?:\s*[-–]\s*(\d+))?$/.exec(part);
      if (!match) return null;
      var start = Number(match[1]);
      var end = match[2] === undefined ? start : Number(match[2]);
      if (start < 1 || start > end || end > max) return null;
      for (var size = start; size <= end; size++) {
        if (!found[size]) {
          found[size] = true;
          sizes.push(size);
        }
      }
    }
    if (!sizes.length) return null;
    return sizes.sort(function (a, b) {
      return a - b;
    });
  };

  // The sizes, with runs as ranges, and their unit, e.g. "8–12, 18 ppem"
  ui.formatSizes = function (sizes, unit) {
    var parts = [];
    for (var i = 0; i < sizes.length; i++) {
      var start = sizes[i];
      while (i + 1 < sizes.length && sizes[i + 1] === sizes[i] + 1) i++;
      parts.push(start === sizes[i] ? String(start) : start + "–" + sizes[i]);
    }
    return parts.join(", ") + (unit ? " " + unit : "");
  };

  // A waterfall's sizes, typed in a field (`input`), starting as `text`:
  //
  // - field.text and field.sizes: the sizes as typed, and the sizes themselves
  // - field.set(text): uses sizes given some other way (e.g. in the URL or the
  //   session), if they can be read, and returns whether they could
  // - field.show(): shows the sizes in the field
  //
  // As sizes are typed, `options.change(field)` is called once they can be read,
  // and `options.render(field)` after a pause in the typing (SIZES_DELAY), as a
  // waterfall can be slow to show, e.g. every character at 150 sizes, and the
  // sizes on the way can be ones that aren't wanted, e.g. "1-15" on the way to
  // "1-150". Enter, or leaving the field, renders it at once. Sizes that can't be
  // read are marked, and go back to the ones shown when the field is left.
  // `options.maxSize` is the largest size (MAX_SIZE by default).
  ui.sizesField = function (input, text, options) {
    var opts = options || {};
    var field = {
      input: input,
      text: String(text),
      sizes: ui.parseSizes(text, opts.maxSize),
      // The field's text when it last changed
      lastText: String(text)
    };
    field.set = function (newText) {
      var sizes = ui.parseSizes(newText, opts.maxSize);
      if (!sizes) return false;
      field.text = String(newText);
      field.sizes = sizes;
      return true;
    };
    field.show = function () {
      input.value = field.lastText = field.text;
      input.className = "sizes-input";
    };
    var timer = null;
    function renderNow() {
      if (timer === null) return;
      clearTimeout(timer);
      timer = null;
      if (opts.render) opts.render(field);
    }
    // Internet Explorer doesn't send "input" events for some changes, so "keyup"
    // and "change" are listened to as well
    ["input", "keyup", "change"].forEach(function (type) {
      input.addEventListener(type, function () {
        if (input.value !== field.lastText) {
          field.lastText = input.value;
          if (!field.set(input.value)) {
            input.className = "sizes-input invalid";
            return;
          }
          input.className = "sizes-input";
          if (opts.change) opts.change(field);
          if (timer !== null) clearTimeout(timer);
          timer = setTimeout(renderNow, ui.SIZES_DELAY);
        }
        if (type === "change") renderNow();
      });
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") renderNow();
    });
    input.addEventListener("blur", function () {
      field.show();
      renderNow();
    });
    return field;
  };

  // A menu's row: its label on the left, and its field on the right, for a table
  // with the "nav-table" class in a "nav-item" (see klim-font-diff-ui.css). `title`
  // is shown when the mouse is over the row.
  ui.menuRow = function (label, field, title) {
    var row = document.createElement("tr");
    if (title) row.title = title;
    var labelCell = document.createElement("td");
    var labelElement = document.createElement("label");
    labelElement.htmlFor = field.id;
    labelElement.textContent = label;
    labelCell.appendChild(labelElement);
    var fieldCell = document.createElement("td");
    fieldCell.appendChild(field);
    row.appendChild(labelCell);
    row.appendChild(fieldCell);
    return row;
  };

  // A menu: a "nav-item" with a heading (optional), and the rows' table
  ui.menu = function (heading, rows) {
    var item = document.createElement("div");
    item.className = "nav-item";
    if (heading) item.appendChild(document.createTextNode(heading));
    var table = document.createElement("table");
    table.className = "nav-table";
    var body = document.createElement("tbody");
    for (var i = 0; i < rows.length; i++) body.appendChild(rows[i]);
    table.appendChild(body);
    item.appendChild(table);
    return item;
  };

  // The strip down the page's left edge, in the colour of the font that's shown
  // (see klim-font-diff-ui.css): the page's element with the "font-strip" id, or a
  // new one at the start of the page
  ui.createStrip = function (font) {
    var strip = document.getElementById("font-strip");
    if (!strip) {
      strip = document.createElement("div");
      strip.id = "font-strip";
      strip.setAttribute("aria-hidden", "true");
      document.body.insertBefore(strip, document.body.firstChild);
    }
    ui.setStrip(strip, font || "old");
    return strip;
  };

  ui.setStrip = function (strip, font) {
    strip.className = font;
  };

  // The details in a title or a waterfall's toggle, e.g. the size, in a lighter
  // weight
  ui.titleDetails = function (text) {
    var span = document.createElement("span");
    span.className = "title-details";
    span.textContent = text;
    return span;
  };

  // A title: a name in bold (as titles are), then the details on the next line
  ui.setBoxTitle = function (element, name, details) {
    var nameSpan = document.createElement("span");
    nameSpan.textContent = name;
    ui.setChildren(element, [
      nameSpan,
      document.createElement("br"),
      ui.titleDetails(details)
    ]);
  };

  // A font's name for a title: its family and style names, and version number
  // (as get_font_names() gives them), with `style` (e.g. a variable font's
  // instance) instead of the font's style name, if given
  ui.fontTitle = function (names, style) {
    return [names.family, style || names.style, names.version]
      .filter(Boolean)
      .join(" ");
  };

  // The text in the font that's shown (`sample`), over the same text in the font
  // that isn't (`ghost`), which is hidden but takes up as much room (see
  // klim-font-diff-ui.css). Both need the "box-text" class. Returns the stack, which
  // takes `sample`'s place if it's on the page.
  ui.textStack = function (sample, ghost) {
    var stack = document.createElement("div");
    stack.className = "text-stack";
    if (sample.parentNode) sample.parentNode.insertBefore(stack, sample);
    ghost.className += " text-ghost";
    ghost.setAttribute("aria-hidden", "true");
    stack.appendChild(sample);
    stack.appendChild(ghost);
    return stack;
  };

  // A waterfall's toggle, a button with the "waterfall-toggle" class: "Show
  // waterfall" or "Hide waterfall", then the sizes in a lighter weight
  ui.setWaterfallToggle = function (button, expanded, details) {
    ui.setChildren(button, [
      document.createTextNode((expanded ? "▾ Hide" : "▸ Show") + " waterfall "),
      ui.titleDetails(details)
    ]);
    button.setAttribute("aria-expanded", String(expanded));
  };

  // Calls `changed(element)` after the text of an editable element changes.
  // Internet Explorer doesn't send "input" events for editable elements.
  ui.listenForEdits = function (element, changed) {
    ["input", "keyup", "blur", "paste", "cut"].forEach(function (type) {
      element.addEventListener(type, function () {
        // After a paste or cut has changed the text
        setTimeout(function () {
          changed(element);
        }, 0);
      });
    });
  };

  window.KlimFontDiffUI = ui;
  window.HintingDiffUI = ui;
})();
