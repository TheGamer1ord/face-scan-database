function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function setupSearch() {
  const input = document.querySelector("#profile-search");
  if (!input) return;
  input.addEventListener("input", () => {
    const query = input.value.trim().toLowerCase();
    document.querySelectorAll("[data-name]").forEach((card) => {
      card.hidden = query.length > 0 && !card.dataset.name.includes(query);
    });
  });
}

function setupCamera(block) {
  const video = block.querySelector("video");
  const preview = block.querySelector("img");
  const placeholder = block.querySelector(".placeholder");
  const input = block.querySelector('input[type="file"]');
  const liveButton = block.querySelector("[data-live]");
  const flipButton = block.querySelector("[data-flip]");
  const shotButton = block.querySelector("[data-shot]");
  const hint = block.querySelector(".hint");
  const canvas = document.createElement("canvas");
  let stream = null;
  let facing = "environment";
  let previewUrl = "";

  function setHint(message) {
    hint.textContent = message;
  }

  function stopStream() {
    if (!stream) return;
    stream.getTracks().forEach((track) => track.stop());
    stream = null;
    video.srcObject = null;
  }

  function showStill(url) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = url;
    preview.src = url;
    preview.hidden = false;
    video.hidden = true;
    placeholder.hidden = true;
    flipButton.hidden = true;
    shotButton.hidden = true;
  }

  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file) return;
    stopStream();
    showStill(URL.createObjectURL(file));
  });

  async function startLive() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setHint("Live camera is not available here. Use Take photo or upload.");
      return;
    }
    stopStream();
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          facingMode: facing,
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
      });
    } catch (_error) {
      setHint("Live camera did not start. On a phone, use Take photo. Mobile browsers block live camera on a plain HTTP address.");
      return;
    }
    video.srcObject = stream;
    video.hidden = false;
    video.classList.toggle("mirror", facing === "user");
    preview.hidden = true;
    placeholder.hidden = true;
    flipButton.hidden = false;
    shotButton.hidden = false;
    await video.play();
  }

  liveButton.addEventListener("click", startLive);
  flipButton.addEventListener("click", () => {
    facing = facing === "user" ? "environment" : "user";
    startLive();
  });
  shotButton.addEventListener("click", () => {
    const width = video.videoWidth;
    const height = video.videoHeight;
    if (!width || !height) {
      setHint("Camera is not ready yet.");
      return;
    }
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    context.save();
    if (facing === "user") {
      context.translate(width, 0);
      context.scale(-1, 1);
    }
    context.drawImage(video, 0, 0, width, height);
    context.restore();
    canvas.toBlob((blob) => {
      if (!blob) {
        setHint("Could not read that frame.");
        return;
      }
      const file = new File([blob], "capture.jpg", { type: "image/jpeg" });
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      input.dispatchEvent(new Event("change"));
    }, "image/jpeg", 0.92);
  });

  const form = block.closest("form");
  if (form && block.dataset.required === "true" && form.id !== "scan-form") {
    form.addEventListener("submit", (event) => {
      if (!input.files || !input.files.length) {
        event.preventDefault();
        setHint("Take a photo or upload one before saving.");
      }
    });
  }

  window.addEventListener("pagehide", stopStream);
}

function kernelTable(kernel) {
  const table = element("table", "kernel");
  const center = Math.floor(kernel.length / 2);
  kernel.forEach((row, y) => {
    const tr = document.createElement("tr");
    row.forEach((value, x) => {
      const cell = element("td", y === center && x === center ? "center" : "", Number(value).toFixed(3));
      tr.appendChild(cell);
    });
    table.appendChild(tr);
  });
  return table;
}

function figure(title, src) {
  const box = element("figure");
  const image = element("img", "frame");
  image.src = src;
  image.alt = title;
  box.appendChild(image);
  box.appendChild(element("figcaption", null, title));
  return box;
}

function addField(list, label, value) {
  if (!value) return;
  const row = element("div");
  row.appendChild(element("dt", null, label));
  row.appendChild(element("dd", null, value));
  list.appendChild(row);
}

function renderMatch(match, expanded) {
  const card = element("article", "match");
  card.appendChild(element("p", "meta", "Rank " + match.rank + " · " + match.confidence + " confidence"));
  card.appendChild(element("h3", "score", match.percent + "%  ·  ZNCC " + Number(match.score).toFixed(3)));
  const bar = element("div", "bar");
  const fill = element("div", "bar-fill");
  fill.style.width = Math.max(0, Math.min(100, match.percent)) + "%";
  bar.appendChild(fill);
  card.appendChild(bar);

  const pair = element("div", "pair");
  pair.appendChild(figure("Saved portrait", match.photo_url));
  pair.appendChild(figure("Saved portrait after the same filter", match.filtered));
  if (expanded && match.difference) {
    pair.appendChild(figure("Absolute difference. Dark pixels agree.", match.difference));
  }
  card.appendChild(pair);

  const heading = element("h3", null, match.full_name);
  card.appendChild(heading);
  const list = element("dl");
  addField(list, "ID number", match.person_code);
  addField(list, "Department / class", match.department);
  if (match.phone) {
    const row = element("div");
    row.appendChild(element("dt", null, "Phone"));
    const phone = element("dd");
    const link = element("a", null, match.phone);
    link.href = "tel:" + String(match.phone).replace(/[^\d+]/g, "");
    phone.appendChild(link);
    row.appendChild(phone);
    list.appendChild(row);
  }
  addField(list, "Notes", match.notes);
  card.appendChild(list);
  if (match.confidence === "Very weak" && expanded) {
    card.appendChild(element(
      "p",
      "hint",
      "This is the nearest saved record, and the correlation is low. Check lighting and framing, and confirm the person is enrolled."
    ));
  }
  return card;
}

function renderResults(data) {
  const root = document.querySelector("#results");
  root.replaceChildren();
  const summary = element(
    "p",
    "meta",
    "Compared " + data.compared + " profiles in " + data.elapsed_ms + " ms. Kernel " + data.ksize + "×" + data.ksize + (data.mode === "mean" ? "." : ". Sigma " + data.sigma + ".")
  );
  root.appendChild(summary);

  const stages = element("div", "stage-row");
  data.panels.forEach((panel) => stages.appendChild(figure(panel.title, panel.image)));
  root.appendChild(stages);

  const kernels = element("div", "kernel-wrap");
  if (data.kernels.mean) {
    const block = element("div");
    block.appendChild(element("h3", null, "Mean kernel"));
    block.appendChild(kernelTable(data.kernels.mean));
    kernels.appendChild(block);
  }
  if (data.kernels.gaussian) {
    const block = element("div");
    block.appendChild(element("h3", null, "Gaussian kernel"));
    block.appendChild(kernelTable(data.kernels.gaussian));
    kernels.appendChild(block);
  }
  root.appendChild(kernels);

  if (!data.matches.length) {
    root.appendChild(element("p", "hint", "No profiles are enrolled yet. The filtered scan is shown above. Add a profile, then scan again."));
    return;
  }
  data.matches.forEach((match, index) => root.appendChild(renderMatch(match, index === 0)));
}

function setupScan() {
  const form = document.querySelector("#scan-form");
  if (!form) return;
  const ksize = form.querySelector('input[name="ksize"]');
  const sigma = form.querySelector('input[name="sigma"]');
  const ksizeOut = document.querySelector("#ksize-out");
  const sigmaOut = document.querySelector("#sigma-out");
  const sigmaField = document.querySelector("#sigma-field");
  const error = document.querySelector("#form-error");
  const submit = form.querySelector('button[type="submit"]');

  function syncControls() {
    ksizeOut.textContent = ksize.value + " × " + ksize.value;
    sigmaOut.textContent = Number(sigma.value).toFixed(1);
    const mode = form.querySelector('input[name="mode"]:checked').value;
    sigma.disabled = mode === "mean";
    sigmaField.style.opacity = mode === "mean" ? "0.45" : "1";
  }

  form.addEventListener("input", syncControls);
  syncControls();

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.hidden = true;
    const photo = form.querySelector('input[type="file"]');
    if (!photo.files || !photo.files.length) {
      error.hidden = false;
      error.textContent = "Take a photo or upload one before matching.";
      return;
    }
    const body = new FormData(form);
    submit.disabled = true;
    const previous = submit.textContent;
    submit.textContent = "Filtering and matching…";
    try {
      const response = await fetch("/api/match", { method: "POST", body });
      const text = await response.text();
      let data;
      try {
        data = JSON.parse(text);
      } catch (_parseError) {
        data = { error: text || "The server did not return a result." };
      }
      if (!response.ok) throw new Error(data.error || "Match failed.");
      renderResults(data);
    } catch (err) {
      error.hidden = false;
      error.textContent = err.message || "Match failed.";
    } finally {
      submit.disabled = false;
      submit.textContent = previous;
    }
  });
}

setupSearch();
document.querySelectorAll("[data-camera]").forEach(setupCamera);
setupScan();
