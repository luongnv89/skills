// Plays the simulation on the home page. The HTML holds the whole story, so the
// page reads the same without this file. Every frame is a function of one clock,
// "time": pause, replay and jump-to-step only change the clock.
//
// Load it in <head> without defer, async or type="module": the first line below
// must run before the browser paints the finished story.
document.documentElement.classList.add("js");

document.addEventListener("DOMContentLoaded", function () {
  "use strict";

  var TYPE = 28; // ms per typed character
  var CUE = 70; // ms between two cues that set no data-wait
  var ENTER = 200; // ms between the last typed character and the next cue
  var HOLD = 1600; // ms to read a finished scene before the next one

  function byId(id) { return document.getElementById(id); }

  function start() {
    var showcase = document.querySelector(".showcase");
    var screen = showcase.querySelector(".stage-screen");
    var control = showcase.querySelector(".stage-control");
    var log = showcase.dataset.mode === "log";
    var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    var clock = 0;
    var cues = [];

    // data-wait on a typed cue is the pause before the typing; on any other cue
    // it is the time the product takes to answer. data-hold keeps a cue on screen
    // before the next one.
    var sceneNodes = showcase.querySelectorAll(".scene");
    var scenes = Array.from(sceneNodes, function (node, i) {
      var scene = { node: node, start: clock };
      node.querySelectorAll(".cue").forEach(function (element) {
        var typed = element.querySelector(".typed");
        var wait = Number(element.dataset.wait) || 0;
        var cue = { node: element, scene: scene, typed: typed, text: "", shown: null, end: Infinity };
        if (typed) {
          cue.text = typed.textContent;
          cue.start = clock + CUE;
          cue.typeAt = cue.start + wait;
          clock = cue.typeAt + cue.text.length * TYPE + ENTER;
        } else {
          cue.start = clock + Math.max(wait, CUE);
          clock = cue.start;
        }
        clock += Number(element.dataset.hold) || 0;
        cues.push(cue);
      });
      // The last scene stays, so nothing waits after it.
      if (i < sceneNodes.length - 1) { clock += Number(node.dataset.hold) || HOLD; }
      return scene;
    });
    var duration = clock;

    // A cue with data-until is a passing state ("Saving"): the named cue replaces it.
    cues.forEach(function (cue) {
      var next = cue.node.dataset.until && byId(cue.node.dataset.until);
      var found = next && cues.find(function (other) { return other.node === next; });
      if (found) { cue.end = found.start; }
    });

    var steps = Array.from(showcase.querySelectorAll(".steps a"), function (link) {
      var node = byId(link.hash.slice(1));
      var scene = scenes.find(function (candidate) { return candidate.node === node; });
      return { link: link, start: scene.start, end: duration };
    });
    steps.forEach(function (step, i) {
      if (i > 0) { steps[i - 1].end = step.start; }
    });

    var time = 0;
    var playing = false;
    var last = null;

    function render() {
      var changed = false;
      var live = null;
      var current = scenes[0];
      scenes.forEach(function (scene) { if (time >= scene.start) { current = scene; } });
      scenes.forEach(function (scene) {
        var visible = scene === current || (log && time >= scene.start);
        if (scene.node.hidden === visible) {
          scene.node.hidden = !visible;
          changed = true;
        }
      });
      cues.forEach(function (cue) {
        var visible = time >= cue.start && time < cue.end;
        if (cue.node.hidden === visible) {
          cue.node.hidden = !visible;
          changed = true;
        }
        if (visible && cue.scene === current) { live = cue; }
        if (cue.typed) {
          var count = Math.max(0, Math.min(cue.text.length, Math.floor((time - cue.typeAt) / TYPE)));
          if (count !== cue.shown) {
            cue.typed.textContent = cue.text.slice(0, count);
            cue.shown = count;
            changed = true;
          }
        }
      });
      cues.forEach(function (cue) { cue.node.classList.toggle("live", cue === live); });
      steps.forEach(function (step, i) {
        var progress = Math.max(0, Math.min(1, (time - step.start) / (step.end - step.start)));
        var active = time >= duration ? i === steps.length - 1 : time >= step.start && time < step.end;
        step.link.style.setProperty("--progress", progress);
        if (active) {
          step.link.setAttribute("aria-current", "step");
        } else {
          step.link.removeAttribute("aria-current");
        }
      });
      if (changed) { follow(live); }
      control.textContent = playing ? "Pause" : time >= duration ? "Replay" : "Play";
    }

    // Keep the newest cue in view when a scene is taller than the screen.
    function follow(live) {
      if (!live) { screen.scrollTop = 0; return; }
      var bottom = live.node.getBoundingClientRect().bottom - screen.getBoundingClientRect().top + screen.scrollTop;
      screen.scrollTop = Math.max(0, bottom + 16 - screen.clientHeight);
    }

    function frame(now) {
      if (!playing) { return; }
      // A background tab gets no frames; the cap keeps it from skipping ahead.
      if (last !== null) { time = Math.min(duration, time + Math.min(now - last, 100)); }
      last = now;
      if (time >= duration) { playing = false; }
      render();
      if (playing) { requestAnimationFrame(frame); }
    }

    function play() {
      if (playing) { return; }
      playing = true;
      last = null;
      requestAnimationFrame(frame);
    }

    function seek(ms) {
      playing = false;
      time = Math.max(0, Math.min(duration, ms));
      render();
    }

    function open(step) {
      if (reduced.matches) {
        // No motion: show the step finished. One ms later is the next step.
        seek(step.end < duration ? step.end - 1 : duration);
      } else {
        time = step.start;
        play();
        render();
      }
    }

    control.addEventListener("click", function () {
      if (playing) {
        playing = false;
      } else if (reduced.matches) {
        time = duration;
      } else {
        if (time >= duration) { time = 0; }
        play();
      }
      render();
    });

    steps.forEach(function (step) {
      step.link.addEventListener("click", function (event) {
        event.preventDefault();
        open(step);
        // On a phone the steps sit below the stage.
        showcase.querySelector(".stage").scrollIntoView({ block: "nearest" });
      });
    });

    // With reduced motion the steps are the controls: there is nothing to play.
    control.hidden = reduced.matches;
    var linked = steps.find(function (step) { return step.link.hash === window.location.hash; });
    if (linked) { open(linked); } else if (reduced.matches) { seek(duration); } else { play(); render(); }

    // For scripts/check_browser.mjs of the simulation-showcase skill.
    window.showcase = {
      duration: duration,
      seek: seek,
      steps: steps.map(function (step) { return { start: step.start, end: step.end }; }),
      passing: cues.filter(function (cue) { return cue.end < Infinity; }).map(function (cue) { return cue.end - 1; })
    };
  }

  function wireCopy() {
    var copy = document.querySelector(".start .copy");
    if (!copy) { return; }
    var source = document.querySelector(".start code");
    var timer;
    function report(label) {
      copy.textContent = label;
      clearTimeout(timer);
      timer = setTimeout(function () { copy.textContent = "Copy"; }, 2000);
    }
    function select() {
      window.getSelection().selectAllChildren(source);
      report("Selected");
    }
    copy.hidden = false;
    copy.addEventListener("click", function () {
      if (!navigator.clipboard) { select(); return; }
      navigator.clipboard.writeText(source.textContent).then(function () { report("Copied"); }, select);
    });
  }

  try {
    start();
    document.documentElement.classList.add("ready");
  } catch (error) {
    // Show the whole story instead of an empty stage.
    document.documentElement.classList.remove("js");
    document.querySelectorAll(".scene, .cue").forEach(function (node) { node.hidden = false; });
    console.error(error);
  }
  wireCopy();
});
