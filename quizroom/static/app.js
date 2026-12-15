(function () {
  "use strict";

  var mode = document.body.getAttribute("data-mode");
  var state = {
    code: null,
    hostToken: null,
    playerId: null,
    playerToken: null,
    deadline: 0,
    duration: 20000,
    polling: null
  };

  function byId(id) { return document.getElementById(id); }

  function show(node, visible) {
    if (!node) { return; }
    if (visible) { node.removeAttribute("hidden"); } else { node.setAttribute("hidden", "hidden"); }
  }

  function readStore(key) {
    try { return window.localStorage.getItem(key); } catch (error) { return null; }
  }

  function writeStore(key, value) {
    try { window.localStorage.setItem(key, value); } catch (error) { /* private mode */ }
  }

  function api(path, options) {
    options = options || {};
    var headers = { Accept: "application/json" };
    if (state.hostToken) { headers["X-Host-Token"] = state.hostToken; }
    if (state.playerId) { headers["X-Player-Id"] = String(state.playerId); }
    if (state.playerToken) { headers["X-Player-Token"] = state.playerToken; }
    var init = { method: options.method || "GET", headers: headers, cache: "no-store" };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
    return fetch(path, init).then(function (response) {
      return response.text().then(function (text) {
        var data = {};
        try { data = text ? JSON.parse(text) : {}; } catch (error) { data = { error: text }; }
        if (!response.ok) {
          var failure = new Error(data.error || ("request failed with " + response.status));
          failure.status = response.status;
          throw failure;
        }
        return data;
      });
    });
  }

  function flash(id, message, isError) {
    var node = byId(id);
    if (!node) { return; }
    node.textContent = message;
    node.className = isError ? "flash error" : "flash";
    show(node, true);
    window.setTimeout(function () { show(node, false); }, isError ? 6000 : 2500);
  }

  function letters(index) { return String.fromCharCode(65 + index); }

  function renderBoard(table, standings) {
    if (!table) { return; }
    table.innerHTML = "";
    var head = document.createElement("tr");
    ["#", "Player", "Score", "Right", "Acc"].forEach(function (label, position) {
      var cell = document.createElement("th");
      cell.textContent = label;
      if (position > 1) { cell.className = "num"; }
      head.appendChild(cell);
    });
    table.appendChild(head);
    (standings || []).forEach(function (item) {
      var row = document.createElement("tr");
      var rank = document.createElement("td");
      rank.textContent = item.rank;
      var name = document.createElement("td");
      name.textContent = item.name;
      var score = document.createElement("td");
      score.className = "num";
      score.textContent = item.score;
      var right = document.createElement("td");
      right.className = "num";
      right.textContent = item.correct;
      var accuracy = document.createElement("td");
      accuracy.className = "num";
      accuracy.textContent = item.accuracy + "%";
      row.appendChild(rank);
      row.appendChild(name);
      row.appendChild(score);
      row.appendChild(right);
      row.appendChild(accuracy);
      table.appendChild(row);
    });
  }

  function startPolling(refresh) {
    if (state.polling) { return; }
    refresh();
    state.polling = window.setInterval(refresh, 1000);
  }

  /* ----------------------------- host console ----------------------------- */

  function hostCreate(event) {
    event.preventDefault();
    var body = {
      title: byId("title").value,
      host: byId("host-name").value,
      pack: byId("pack").value,
      count: byId("count").value,
      duration: byId("duration").value,
      base_points: byId("base-points").value,
      shuffle: byId("shuffle").checked,
      allow_late_join: byId("late-join").checked,
      questions: byId("custom").value
    };
    api("/api/rooms", { method: "POST", body: body }).then(function (data) {
      state.code = data.code;
      state.hostToken = data.host_token;
      writeStore("host:" + data.code, data.host_token);
      show(byId("create-panel"), false);
      show(byId("console-panel"), true);
      byId("room-code").textContent = data.code;
      byId("join-link").textContent = window.location.origin + "/r/" + data.code;
      startPolling(hostRefresh);
    }).catch(function (error) {
      flash("create-flash", error.message, true);
    });
  }

  function hostRefresh() {
    if (!state.code) { return; }
    api("/api/rooms/" + state.code).then(function (data) {
      renderHost(data);
    }).catch(function (error) {
      if (error.status === 404) { flash("create-flash", "That room is gone.", true); }
    });
  }

  function hostError(error) {
    var node = byId("status-line");
    if (node) { node.textContent = "Problem: " + error.message; }
  }

  function hostAction(action) {
    return function () {
      api("/api/rooms/" + state.code + "/" + action, { method: "POST", body: {} })
        .then(hostRefresh)
        .catch(hostError);
    };
  }

  function renderHost(data) {
    byId("room-title").textContent = data.title;
    byId("room-meta").textContent = data.total_questions + " questions, round " + data.round
      + ", " + Math.round(data.duration_ms / 1000) + " seconds each";
    var labels = {
      lobby: "Lobby - waiting for players to join",
      question: "Question open - players are answering",
      feedback: "Answer revealed",
      results: "Quiz finished"
    };
    byId("status-line").textContent = labels[data.status] || data.status;
    show(byId("btn-start"), data.status === "lobby");
    show(byId("btn-reveal"), data.status === "question");
    show(byId("btn-next"), data.status === "feedback");
    show(byId("btn-end"), data.status !== "results");
    show(byId("btn-reset"), data.status === "results");

    var players = byId("players");
    players.innerHTML = "";
    data.players.forEach(function (player) {
      var item = document.createElement("li");
      var name = document.createElement("span");
      name.textContent = player.name;
      var score = document.createElement("span");
      score.textContent = player.score;
      item.appendChild(name);
      item.appendChild(score);
      players.appendChild(item);
    });

    renderBoard(byId("leaderboard"), data.leaderboard);

    var card = byId("question-card");
    if (data.question) {
      show(card, true);
      byId("question-index").textContent = "Question " + data.question.index + " of " + data.question.total;
      byId("question-prompt").textContent = data.question.prompt;
      var list = byId("question-choices");
      list.innerHTML = "";
      data.question.choices.forEach(function (choice) {
        var item = document.createElement("li");
        var letter = document.createElement("span");
        letter.className = "choice-letter";
        letter.textContent = letters(choice.index);
        var text = document.createElement("span");
        text.className = "choice-text";
        text.textContent = choice.text;
        item.appendChild(letter);
        item.appendChild(text);
        if (data.tally) {
          if (choice.index === data.question.correct_index) { item.className = "choice correct"; }
          var count = document.createElement("span");
          count.className = "choice-count";
          count.textContent = data.tally[choice.index] + " chose this";
          item.appendChild(count);
        }
        list.appendChild(item);
      });
      var note = byId("tally-note");
      if (data.tally) {
        var answered = data.tally.reduce(function (total, count) { return total + count; }, 0);
        note.textContent = answered + " answers in, " + data.tally[data.question.correct_index] + " of them right";
        show(note, true);
      } else {
        show(note, false);
      }
    } else {
      show(card, false);
    }

    if (data.results) {
      show(byId("results-card"), true);
      renderBoard(byId("results-table"), data.results.standings);
      renderBreakdown(data.results.questions);
    } else {
      show(byId("results-card"), false);
    }
  }

  function renderBreakdown(questions) {
    var box = byId("breakdown");
    box.innerHTML = "";
    (questions || []).forEach(function (item) {
      var wrap = document.createElement("div");
      wrap.className = "breakdown-item";
      var title = document.createElement("h4");
      title.textContent = "Q" + item.index + ". " + item.prompt;
      var answer = document.createElement("p");
      var stats = document.createElement("p");
      wrap.appendChild(title);
      if (item.revealed) {
        answer.textContent = "Correct answer: " + item.correct_text;
        stats.textContent = item.answered + " answered, " + item.correct + " right";
        wrap.appendChild(answer);
        wrap.appendChild(stats);
        if (item.explanation) {
          var note = document.createElement("p");
          note.textContent = item.explanation;
          wrap.appendChild(note);
        }
      } else {
        answer.textContent = "The answer to this question is still hidden";
        wrap.appendChild(answer);
      }
      box.appendChild(wrap);
    });
  }

  function downloadFile(path, filename) {
    var headers = {};
    if (state.hostToken) { headers["X-Host-Token"] = state.hostToken; }
    fetch(path, { headers: headers }).then(function (response) {
      return response.text();
    }).then(function (text) {
      var blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    }).catch(hostError);
  }

  function copyJoinLink() {
    var link = window.location.origin + "/r/" + state.code;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(link).then(function () {
        byId("status-line").textContent = "Join link copied: " + link;
      }).catch(function () {
        byId("status-line").textContent = "Join link: " + link;
      });
    } else {
      byId("status-line").textContent = "Join link: " + link;
    }
  }

  function hostBootstrap() {
    var params = new URLSearchParams(window.location.search);
    var code = params.get("code");
    if (!code) { return; }
    var token = readStore("host:" + code.toUpperCase());
    if (!token) { return; }
    state.code = code.toUpperCase();
    state.hostToken = token;
    show(byId("create-panel"), false);
    show(byId("console-panel"), true);
    startPolling(hostRefresh);
  }

  /* ------------------------------ phone client ----------------------------- */

  function joinRoom(event) {
    event.preventDefault();
    var code = byId("room-code-input").value.trim().toUpperCase();
    var name = byId("player-name").value.trim();
    if (!code || !name) {
      flash("join-flash", "Enter the room code and your name.", true);
      return;
    }
    api("/api/rooms/" + code + "/join", { method: "POST", body: { name: name } }).then(function (data) {
      state.code = data.code;
      state.playerId = data.player_id;
      state.playerToken = data.token;
      writeStore("player:" + data.code, data.player_id + ":" + data.token);
      show(byId("join-panel"), false);
      show(byId("play-panel"), true);
      startPolling(playerRefresh);
    }).catch(function (error) {
      flash("join-flash", error.message, true);
    });
  }

  function playerRefresh() {
    if (!state.code) { return; }
    api("/api/rooms/" + state.code).then(function (data) {
      renderPlayer(data);
    }).catch(function (error) {
      if (error.status === 404) { flash("play-flash", "That room does not exist any more.", true); }
    });
  }

  function playerAnswer(choiceIndex) {
    if (!state.code || !state.playerId) { return; }
    api("/api/rooms/" + state.code + "/answer", {
      method: "POST",
      body: { player_id: state.playerId, token: state.playerToken, choice: choiceIndex }
    }).then(function () {
      show(byId("locked-note"), true);
      playerRefresh();
    }).catch(function (error) {
      flash("play-flash", error.message, true);
    });
  }

  function renderPlayer(data) {
    byId("play-title").textContent = data.title;
    var meta = data.total_questions + " questions";
    if (data.question) { meta = "Question " + data.question.index + " of " + data.total_questions; }
    meta += " - " + data.players.length + (data.players.length === 1 ? " player" : " players");
    byId("play-meta").textContent = meta;
    if (data.me) {
      byId("my-score").textContent = data.me.score;
      byId("my-name").textContent = data.me.name
        + (data.me.streak > 1 ? " - " + data.me.streak + " in a row" : "");
    }

    show(byId("waiting"), data.status === "lobby");
    byId("waiting-players").textContent = data.players.map(function (player) {
      return player.name;
    }).join(", ");

    var question = data.question;
    var hasQuestion = !!question && (data.status === "question" || data.status === "feedback");
    show(byId("question-card"), hasQuestion);
    show(byId("feedback-card"), data.status === "feedback" && !!question);
    show(byId("results-card"), data.status === "results");

    if (hasQuestion) {
      byId("question-prompt").textContent = question.prompt;
      var list = byId("question-choices");
      list.innerHTML = "";
      question.choices.forEach(function (choice) {
        var button = document.createElement("button");
        button.type = "button";
        var letter = document.createElement("span");
        letter.className = "choice-letter";
        letter.textContent = letters(choice.index);
        var text = document.createElement("span");
        text.className = "choice-text";
        text.textContent = choice.text;
        button.appendChild(letter);
        button.appendChild(text);
        button.addEventListener("click", function () { playerAnswer(choice.index); });
        if (data.status === "feedback") {
          button.disabled = true;
          if (choice.index === question.correct_index) { button.className = "correct"; }
          else if (data.me && data.me.choice === choice.index) { button.className = "wrong"; }
        } else if (data.me && data.me.answered) {
          button.disabled = true;
          if (data.me.choice === choice.index) { button.className = "picked"; }
        }
        list.appendChild(button);
      });
    }

    if (data.status === "question") {
      state.deadline = Date.now() + data.remaining_ms;
      state.duration = data.duration_ms;
      updateTimer();
      show(byId("locked-note"), !!(data.me && data.me.answered));
    } else {
      show(byId("locked-note"), false);
    }

    if (data.status === "feedback" && question) {
      var mine = data.me && data.me.choice === question.correct_index;
      byId("feedback-title").textContent = mine ? "Correct"
        : (data.me && data.me.answered ? "Not this time" : "The answer was");
      byId("feedback-text").textContent = question.choices[question.correct_index].text;
      byId("feedback-points").textContent = data.me && data.me.answered
        ? (mine ? "+" + data.me.points + " points" : "No points this time and the streak is gone")
        : "You did not answer in time.";
      byId("feedback-note").textContent = question.explanation || "";
      renderBoard(byId("play-leaderboard"), data.leaderboard);
    }

    if (data.status === "results" && data.results) {
      renderBoard(byId("play-results"), data.results.standings);
      byId("results-note").textContent = "That is " + data.results.title + " done. Thanks for playing.";
    }
  }

  function updateTimer() {
    var fill = byId("timer-fill");
    var label = byId("timer-label");
    if (!fill) { return; }
    var left = Math.max(0, state.deadline - Date.now());
    var ratio = state.duration > 0 ? left / state.duration : 0;
    fill.style.width = Math.max(0, Math.min(100, ratio * 100)) + "%";
    fill.className = ratio < 0.25 ? "timer-fill urgent" : "timer-fill";
    if (label) { label.textContent = Math.ceil(left / 1000) + " seconds left"; }
  }

  function playBootstrap() {
    var params = new URLSearchParams(window.location.search);
    var code = params.get("code");
    if (!code) { return; }
    byId("room-code-input").value = code.toUpperCase();
    var saved = readStore("player:" + code.toUpperCase());
    if (!saved) { return; }
    var parts = saved.split(":");
    state.code = code.toUpperCase();
    state.playerId = parts[0];
    state.playerToken = parts.slice(1).join(":");
    show(byId("join-panel"), false);
    show(byId("play-panel"), true);
    startPolling(playerRefresh);
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (mode === "host") {
      var form = byId("create-form");
      if (form) { form.addEventListener("submit", hostCreate); }
      var picker = byId("pack");
      if (picker) {
        picker.addEventListener("change", function () {
          show(byId("custom-wrap"), picker.value === "custom");
        });
      }
      byId("btn-start").addEventListener("click", hostAction("start"));
      byId("btn-reveal").addEventListener("click", hostAction("next"));
      byId("btn-next").addEventListener("click", hostAction("next"));
      byId("btn-end").addEventListener("click", hostAction("end"));
      byId("btn-reset").addEventListener("click", hostAction("reset"));
      byId("copy-code").addEventListener("click", copyJoinLink);
      byId("export-players").addEventListener("click", function () {
        downloadFile("/api/rooms/" + state.code + "/export.csv?kind=players", "quizroom-players.csv");
      });
      byId("export-questions").addEventListener("click", function () {
        downloadFile("/api/rooms/" + state.code + "/export.csv?kind=questions", "quizroom-questions.csv");
      });
      byId("export-md").addEventListener("click", function () {
        downloadFile("/api/rooms/" + state.code + "/export.md", "quizroom-recap.md");
      });
      hostBootstrap();
    }
    if (mode === "play") {
      byId("join-form").addEventListener("submit", joinRoom);
      playBootstrap();
      window.setInterval(updateTimer, 100);
    }
  });
}());
