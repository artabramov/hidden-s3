"use strict";

const $ = id => document.getElementById(id);
const API = document.documentElement.dataset.apiPrefix.replace(/\/$/, "") + "/gocryptfs";

const preview = location.protocol === "file:";
const live = location.protocol === "https:" ||
  (
    location.protocol === "http:" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)
  );

let health = null;
let action = null;
let defaultAction = null;
let selectedAction = null;
let busy = false;
let poll = 0;

const buttonLabels = {
  init: "Initialize storage",
  mount: "Mount storage",
  unmount: "Unmount storage",
  reveal: "Reveal credentials",
  rotate: "Rotate master password",
  reset: "Reset storage"
};

const passwordFields = [
  "password",
  "changed-password",
  "confirmation"
];

if (live) {
  const webgui = new URL(location.origin);
  webgui.port = document.documentElement.dataset.webguiPort;
  webgui.pathname = "/";
  $("open-storage").dataset.href = webgui.href;
}

function message(text, kind = "info") {
  const element = $("message");
  const formError = $("form-error");

  const toast = bootstrap.Toast.getOrCreateInstance(element, {
    autohide: true,
    delay: 10000,
    animation: false
  });

  if (kind === "error") {
    toast.hide();

    formError.textContent = text;
    formError.hidden = !text;
    return;
  }

  formError.textContent = "";
  formError.hidden = true;

  if (!text) {
    toast.hide();
    return;
  }

  $("message-text").textContent = text;

  toast.show();
}

function setFieldError(id, text) {
  const input = $(id);
  const label = $(id + "-label");
  const feedback = $(id + "-error");

  input.classList.add("is-invalid");
  input.setAttribute("aria-invalid", "true");

  label.classList.add("text-danger");

  feedback.textContent = text;
  feedback.hidden = false;
}

function clearFieldError(id) {
  const input = $(id);
  const label = $(id + "-label");
  const feedback = $(id + "-error");

  input.classList.remove("is-invalid");
  input.removeAttribute("aria-invalid");

  label.classList.remove("text-danger");

  feedback.textContent = "";
  feedback.hidden = true;
}

function clearFieldErrors() {
  for (const id of passwordFields) {
    clearFieldError(id);
  }
}

for (const id of passwordFields) {
  $(id).addEventListener("input", () => {
    clearFieldError(id);

    if (id === "password" || id === "changed-password") {
      clearFieldError("confirmation");
    }
  });
}

$("operation-form").addEventListener("invalid", event => {
  const input = event.target;

  if (!passwordFields.includes(input.id)) {
    return;
  }

  event.preventDefault();
  message("");

  let text = "Invalid password.";

  if (input.validity.valueMissing) {
    text = "This field is required.";
  } else if (input.validity.tooShort) {
    text = "Enter at least " + input.minLength + " characters.";
  } else if (input.validity.tooLong) {
    text = "Enter no more than " + input.maxLength + " characters.";
  }

  setFieldError(input.id, text);
}, true);

function clearPassword() {
  $("password").value = "";
  $("changed-password").value = "";
  $("confirmation").value = "";
}

function clearCredentials() {
  $("credentials-panel").classList.add("d-none");
  $("passphrase-field").classList.add("d-none");
  $("tls-fields").classList.add("d-none");

  $("access-key").textContent = "";
  $("secret-key").textContent = "";
  $("gocryptfs-passphrase").textContent = "";
  $("tls-self-signed").textContent = "";
  $("tls-expiry").textContent = "";
  $("tls-fingerprint").textContent = "";
}

function formatTlsExpiry(days) {
  if (days === null) {
    return "Unknown";
  }

  if (days < 0) {
    return "Expired";
  }

  return days + " days";
}

function render() {
  const previousAction = action;

  defaultAction = null;

  let description = "The REST API is unavailable.";
  let canOpen = false;

  if (health) {
    const {
      version,
      is_cipherdir_created: created,
      is_cipherdir_mounted: mounted,
      is_versity_created: credentials,
      is_versity_running: running,
      is_watchdog_alive: watchdog
    } = health;

    $("version").textContent = version || "—";

    $("filesystem").textContent = mounted
      ? "Mounted"
      : created
        ? "Unmounted"
        : "Not initialized";

    $("gateway").textContent = running ? "Running" : "Stopped";
    $("watchdog").textContent = watchdog ? "Active" : "Inactive";
    $("initialized").textContent = created ? "Yes" : "No";

    if (!created && !mounted && !credentials && !running) {
      defaultAction = "init";
      description = "";

    } else if (created && credentials && !mounted && !running) {
      defaultAction = "mount";
      description = "";

    } else if (created && mounted) {
      canOpen = running && watchdog && credentials;
      defaultAction = "unmount";
      description = canOpen
        ? ""
        : "The filesystem is mounted, but the runtime is not fully ready.";

    } else {
      description = "Storage components are in an unexpected state. Check the server logs before continuing.";
    }

  } else {
    for (const id of [
      "version",
      "initialized",
      "filesystem",
      "gateway",
      "watchdog"
    ]) {
      $(id).textContent = "—";
    }
  }

  const canManage = live &&
    health?.is_versity_created === true &&
    ["mount", "unmount"].includes(defaultAction);

  if (!canManage) {
    selectedAction = null;
  }

  action = selectedAction || defaultAction;

  if (previousAction !== action) {
    clearPassword();
    clearFieldErrors();
  }

  $("operation-description").textContent = description;
  $("operation-description").hidden = !description;

  const storageLink = $("open-storage");
  const storageAvailable = canOpen && live;

  storageLink.classList.toggle("disabled", !storageAvailable);
  storageLink.setAttribute("aria-disabled", String(!storageAvailable));

  if (storageAvailable) {
    storageLink.href = storageLink.dataset.href;
    storageLink.removeAttribute("tabindex");
  } else {
    storageLink.removeAttribute("href");
    storageLink.tabIndex = -1;
  }

  $("operation-form").hidden = !action || !live;
  $("submit-container").hidden = !action || !live;

  const isInit = action === "init";
  const isRotate = action === "rotate";
  const confirmPassword = isInit || isRotate;

  $("password-label").textContent = isRotate
    ? "Current master password"
    : "Master password";

  $("password").placeholder = $("password-label").textContent;
  $("password-hint").hidden = !isInit;

  $("password").minLength = isInit ? 16 : 0;

  if (isInit) {
    $("password").maxLength = 1024;
  } else {
    $("password").removeAttribute("maxlength");
  }

  $("password").disabled = busy;

  $("changed-password-field").hidden = !isRotate;
  $("changed-password").disabled = !isRotate || busy;
  $("changed-password").required = isRotate;

  $("confirmation-field").hidden = !confirmPassword;
  $("confirmation").disabled = !confirmPassword || busy;
  $("confirmation").required = confirmPassword;

  $("submit-label").textContent = busy
    ? "Please wait…"
    : buttonLabels[action] || "Unavailable";

  $("submit-button").disabled = !action || busy || !live;

  $("default-action-option").textContent = buttonLabels[defaultAction] || "Unavailable";

  for (const id of ["reveal-option", "rotate-option", "reset-option"]) {
    $(id).hidden = !canManage;
    $(id).disabled = !canManage;
  }

  $("operation-label").textContent = buttonLabels[action] || "Unavailable";
  $("operation-select").disabled = busy || !live || !canManage;

  if ($("operation-select").disabled) {
    window.bootstrap?.Dropdown.getInstance($("operation-select"))?.hide();
  }

  $("submit-button").classList.toggle("btn-danger", action === "reset");
  $("submit-button").classList.toggle("btn-light", action !== "reset");

  $("refresh").disabled = busy || !live;

  const storageReady =
    health?.is_cipherdir_created === true &&
    health.is_cipherdir_mounted === true &&
    health.is_versity_created === true &&
    health.is_versity_running === true &&
    health.is_watchdog_alive === true;

  const storageStatus = $("storage-status");

  storageStatus.textContent = storageReady
    ? "STORAGE IS READY"
    : "STORAGE IS NOT READY";

  storageStatus.classList.toggle("text-success", storageReady);
  storageStatus.classList.toggle("text-danger", !storageReady);
  $("browse-storage-container").hidden = !storageReady || !live;
}

function selectOperation(operation) {
  if (busy || !live || $("operation-select").disabled) {
    return;
  }

  if (operation === defaultAction) {
    selectedAction = null;
  } else if (["reveal", "rotate", "reset"].includes(operation)) {
    selectedAction = operation;
  } else {
    return;
  }

  message("");
  clearFieldErrors();
  render();
}

$("default-action-option").addEventListener("click", () => selectOperation(defaultAction));
$("reveal-option").addEventListener("click", () => selectOperation("reveal"));
$("rotate-option").addEventListener("click", () => selectOperation("rotate"));
$("reset-option").addEventListener("click", () => selectOperation("reset"));

async function refresh(force = false) {
  if (!live || (busy && !force)) {
    return;
  }

  const sequence = ++poll;

  try {
    const response = await fetch(API + "/health", {
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error",
      signal: AbortSignal.timeout(8000)
    });

    if (!response.ok) {
      throw new Error("Status request failed");
    }

    const data = await response.json();

    for (const key of [
      "is_cipherdir_created",
      "is_cipherdir_mounted",
      "is_versity_created",
      "is_versity_running",
      "is_watchdog_alive"
    ]) {
      if (typeof data[key] !== "boolean") {
        throw new Error("Invalid status response");
      }
    }

    if (sequence !== poll || (busy && !force)) {
      return;
    }

    health = data;

    $("last-checked").textContent =
      "Last checked: " + new Date().toLocaleTimeString();

  } catch {
    if (sequence !== poll || (busy && !force)) {
      return;
    }

    health = null;
    $("last-checked").textContent = "Status unavailable";
  }

  render();
}

const errors = {
  401: "Incorrect master password.",
  422: "Invalid request. Check the master password requirements.",
  502: "Storage is in a conflicting state. Refresh the status.",
  503: "Required storage infrastructure or secrets are unavailable."
};

async function showValidationErrors(response, operation) {
  let details;

  try {
    const data = await response.json();
    details = data.detail;
  } catch {
    message(errors[422], "error");
    return;
  }

  let found = false;

  if (Array.isArray(details)) {
    for (const detail of details) {
      const loc = detail?.loc;

      if (!Array.isArray(loc) || loc.length !== 2 || loc[0] !== "body") {
        continue;
      }

      const field = loc[1];

      let id = null;

      if (field === "master_password" || field === "current_master_password") {
        id = "password";
      } else if (field === "changed_master_password" && operation === "rotate") {
        id = "changed-password";
      }

      if (!id) {
        continue;
      }

      const isNewPassword =
        (operation === "init" && id === "password") ||
        id === "changed-password";

      setFieldError(
        id,
        isNewPassword
          ? "Use 16–1024 characters, including upper- and lowercase letters and a digit."
          : "Invalid master password."
      );

      found = true;
    }
  }

  if (!found) {
    message(errors[422], "error");
  }
}

$("operation-form").addEventListener("submit", async event => {
  event.preventDefault();

  if (!live || busy || !action || !health) {
    return;
  }

  const operation = action;

  let password = $("password").value;
  let changedPassword = $("changed-password").value;

  if (
    (operation === "init" && password !== $("confirmation").value) ||
    (operation === "rotate" && changedPassword !== $("confirmation").value)
  ) {
    message("");
    setFieldError("confirmation", "Master passwords do not match.");
    return;
  }

  if (operation === "init" && !confirm("Initialize a new encrypted storage?")) {
    return;
  }

  busy = true;
  ++poll;

  clearPassword();
  clearFieldErrors();

  if (operation === "reveal" || operation === "reset") {
    clearCredentials();
  }

  message("");
  render();

  try {
    const response = await fetch(API + "/" + operation, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(operation === "rotate"
        ? {
          current_master_password: password,
          changed_master_password: changedPassword
        }
        : {
          master_password: password
        }),
      cache: "no-store",
      credentials: "same-origin",
      redirect: "error"
    });

    if (!response.ok) {

      if (response.status === 401) {
        setFieldError("password", errors[401]);

      } else if (response.status === 422) {
        await showValidationErrors(response, operation);

      } else {
        message(
          errors[response.status] ||
          "Operation failed (HTTP " + response.status + ").",
          "error"
        );
      }

    } else {
      if (operation === "init") {
        const data = await response.json();

        clearCredentials();

        $("access-key").textContent = data.access_key;
        $("secret-key").textContent = data.secret_key;
        $("credentials-panel").classList.remove("d-none");

      } else if (operation === "reveal") {
        const data = await response.json();

        $("gocryptfs-passphrase").textContent = data.gocryptfs_passphrase;
        $("access-key").textContent = data.versity_access_key;
        $("secret-key").textContent = data.versity_secret_key;
        $("tls-self-signed").textContent = data.is_tls_self_signed === null
          ? "Unknown"
          : data.is_tls_self_signed
            ? "Yes"
            : "No";
        $("tls-expiry").textContent = formatTlsExpiry(data.tls_days_remaining);
        $("tls-fingerprint").textContent = data.tls_fingerprint || "Unknown";

        $("passphrase-field").classList.remove("d-none");
        $("tls-fields").classList.remove("d-none");
        $("credentials-panel").classList.remove("d-none");

      } else if (operation === "unmount" || operation === "reset") {
        clearCredentials();
      }

      selectedAction = null;

      message("Operation completed", "success");
    }

  } catch {
    message(
      "No response from the API. Check the storage status before retrying.",
      "error"
    );

  } finally {
    password = "";
    changedPassword = "";

    await refresh(true);

    busy = false;
    render();
  }
});

$("dismiss-credentials").addEventListener("click", clearCredentials);
$("refresh").addEventListener("click", () => refresh());

window.addEventListener("pagehide", () => {
  clearPassword();
  clearFieldErrors();
  clearCredentials();
});

if (preview) {
  $("preview-notice").hidden = false;

  health = {
    version: "0.0.0",
    is_cipherdir_created: true,
    is_cipherdir_mounted: false,
    is_versity_created: true,
    is_versity_running: false,
    is_watchdog_alive: true
  };

  render();

  $("operation-form").hidden = false;
  $("submit-container").hidden = false;
  $("password").disabled = true;
  $("last-checked").textContent = "Local preview";

} else if (live) {

  refresh();

  setInterval(refresh, 5000);

} else {

  render();

  message("HTTPS is required for storage management.", "error");

}