"use strict";

import { Drawer, Toast } from "/ui/assets/bootstrap-6.0.0-alpha.2.bundle.min.js";

const $ = id => document.getElementById(id);

// Same-origin REST base from <html data-api-prefix>, gocryptfs endpoints.
const API = document.documentElement.dataset.apiPrefix.replace(/\/$/, "") + "/gocryptfs";
const HEALTH_URL = API + "/health";

const HEALTH_POLL_INTERVAL_MS = 5000;
const HEALTH_FETCH_TIMEOUT_MS = 8000;
const OPERATION_FETCH_TIMEOUT_MS = 30000;
const SUCCESS_TOAST_DELAY_MS = 10000;

const ID_SUCCESS_TOAST = "success-toast";
const ID_SUCCESS_TOAST_MESSAGE = "success-toast-message";

const SUCCESS_TOAST_MESSAGES = {
  init: "The encrypted filesystem has been created, and the secrets have been encrypted and saved to the secrets volume. The storage is ready to be mounted.",
  mount: "Storage mounted successfully. The S3 gateway is running, and data is now accessible according to IAM permissions.",
  unmount: "Storage unmounted successfully. The S3 gateway has been stopped, and all stored data remains encrypted.",
  rotate: "Master password rotated successfully. The new master password is now required for all operations.",
  reset: "Storage reset successfully. All stored data and storage secrets have been deleted. The storage is ready to be initialized again."
};

const ID_STATE_CHECKED = "state-checked";
const ID_STORAGE_STATE = "storage-state";
const ID_STORAGE_DESCRIPTION = "storage-description";
const ID_WATCHDOG_STATE = "watchdog-state";
const ID_REFRESH = "refresh";
const ID_INITIALIZE_OPEN = "initialize-open";
const ID_OPERATIONS_MENU = "operations-menu";
const ID_MENU_MOUNT = "menu-mount";
const ID_MENU_UNMOUNT = "menu-unmount";
const ID_BROWSE_VERSITY = "browse-versity";

const WEBGUI_PORT = document.documentElement.dataset.webguiPort;

const STORAGE_NOT_INITIALIZED = "STORAGE NOT INITIALIZED";
const STORAGE_MOUNTED = "STORAGE MOUNTED";
const STORAGE_UNMOUNTED = "STORAGE UNMOUNTED";
const STORAGE_INCONSISTENT = "STORAGE IN AN INCONSISTENT STATE";

// Main-screen description: one paragraph per storage state.
const STORAGE_DESCRIPTIONS = {
  [STORAGE_NOT_INITIALIZED]:
    "The encrypted storage has not been created yet. Initialize it with a master password to begin.",
  [STORAGE_MOUNTED]:
    "The encrypted storage is mounted, and data is accessible through the S3 gateway. Files are transparently encrypted on write and decrypted on read.",
  [STORAGE_UNMOUNTED]:
    "The encrypted storage is unmounted, and data is inaccessible through the S3 gateway. All files remain encrypted at rest.",
  [STORAGE_INCONSISTENT]:
    "The storage parameters do not match any expected state. Data accessibility and the status of the S3 gateway cannot be reliably determined. A manual restart of the application is required."
};

const ID_INIT_DRAWER = "initializeDrawer";
const ID_INIT_PASSWORD = "master-password";
const ID_INIT_CONFIRM = "confirm-master-password";
const ID_INIT_WARNING = "init-warning";
const ID_INIT_ERROR = "init-error";
const ID_INIT_CONFIRM_ERROR = "init-confirm-error";
const ID_INIT_SUBMIT = "init-submit";

const ID_ROTATE_DRAWER = "rotateDrawer";
const ID_ROTATE_PASSWORD = "rotate-master-password";
const ID_ROTATE_NEW_PASSWORD = "rotate-new-master-password";
const ID_ROTATE_CONFIRM = "rotate-confirm-master-password";
const ID_ROTATE_WARNING = "rotate-warning";
const ID_ROTATE_ERROR = "rotate-error";
const ID_ROTATE_NEW_ERROR = "rotate-new-error";
const ID_ROTATE_CONFIRM_ERROR = "rotate-confirm-error";
const ID_ROTATE_SUBMIT = "rotate-submit";

const ID_MOUNT_DRAWER = "mountDrawer";
const ID_MOUNT_PASSWORD = "mount-master-password";
const ID_MOUNT_WARNING = "mount-warning";
const ID_MOUNT_ERROR = "mount-error";
const ID_MOUNT_SUBMIT = "mount-submit";

const ID_UNMOUNT_DRAWER = "unmountDrawer";
const ID_UNMOUNT_PASSWORD = "unmount-master-password";
const ID_UNMOUNT_WARNING = "unmount-warning";
const ID_UNMOUNT_ERROR = "unmount-error";
const ID_UNMOUNT_SUBMIT = "unmount-submit";

const ID_REVEAL_DRAWER = "revealDrawer";
const ID_REVEAL_PASSWORD = "reveal-master-password";
const ID_REVEAL_WARNING = "reveal-warning";
const ID_REVEAL_ERROR = "reveal-error";
const ID_REVEAL_SUBMIT = "reveal-submit";

const ID_CREDENTIALS_DRAWER = "credentialsDrawer";

// [element id, reveal-response field]
const CREDENTIAL_FIELDS = [
  ["cred-gocryptfs-passphrase", "gocryptfs_passphrase"],
  ["cred-versity-access-key", "versity_access_key"],
  ["cred-versity-secret-key", "versity_secret_key"],
  ["cred-tls-self-signed", "is_tls_self_signed"],
  ["cred-tls-days-remaining", "tls_days_remaining"],
  ["cred-tls-fingerprint", "tls_fingerprint"]
];

const ID_RESET_DRAWER = "resetDrawer";
const ID_RESET_PASSWORD = "reset-master-password";
const ID_RESET_CONFIRM = "reset-confirm-text";
const ID_RESET_WARNING = "reset-warning";
const ID_RESET_ERROR = "reset-error";
const ID_RESET_SUBMIT = "reset-submit";
const RESET_CONFIRM_WORD = "RESET";

const OPERATION_INIT = "init";
const OPERATION_MOUNT = "mount";
const OPERATION_UNMOUNT = "unmount";
const OPERATION_REVEAL = "reveal";
const OPERATION_ROTATE = "rotate";
const OPERATION_RESET = "reset";

const PASSWORDS_DO_NOT_MATCH = "Master passwords do not match.";

const WATCHDOG_RUNNING = "WATCHDOG RUNNING";
const WATCHDOG_STOPPED = "WATCHDOG STOPPED";

const FETCH_OPTIONS = {
  cache: "no-store",
  credentials: "same-origin",
  redirect: "error"
};

const OPERATION_ERRORS = {
  401: "Incorrect master password.",
  422: "Invalid request. Check the master password requirements.",
  502: "Storage is in a conflicting state. Refresh the status.",
  503: "Required storage infrastructure or secrets are unavailable."
};

const OPERATION_NETWORK_ERROR =
  "No response from the API. Check the storage status before retrying.";

// Warning checkbox unlocks the matching drawer submit button.
const CHECKBOX_SUBMIT_PAIRS = [
  [ID_INIT_WARNING, ID_INIT_SUBMIT],
  [ID_MOUNT_WARNING, ID_MOUNT_SUBMIT],
  [ID_UNMOUNT_WARNING, ID_UNMOUNT_SUBMIT],
  [ID_REVEAL_WARNING, ID_REVEAL_SUBMIT],
  [ID_ROTATE_WARNING, ID_ROTATE_SUBMIT]
];

// Monotonic counter: drop stale responses when a newer refresh already started.
let poll = 0;
let busy = false;

function bindCheckboxSubmit(checkboxId, submitId) {
  const checkbox = $(checkboxId);
  const submit = $(submitId);
  if (!checkbox || !submit) {
    return;
  }
  checkbox.addEventListener("change", () => {
    submit.disabled = !checkbox.checked || busy;
  });
}

for (const [checkboxId, submitId] of CHECKBOX_SUBMIT_PAIRS) {
  bindCheckboxSubmit(checkboxId, submitId);
}

// Reset submit stays disabled until confirmation is exactly RESET and warning is checked.
function updateResetSubmit() {
  const confirmInput = $(ID_RESET_CONFIRM);
  const checkbox = $(ID_RESET_WARNING);
  const submit = $(ID_RESET_SUBMIT);
  if (!confirmInput || !checkbox || !submit) {
    return;
  }
  submit.disabled =
    busy ||
    !checkbox.checked ||
    confirmInput.value !== RESET_CONFIRM_WORD;
}

$(ID_RESET_CONFIRM).addEventListener("input", updateResetSubmit);
$(ID_RESET_WARNING).addEventListener("change", updateResetSubmit);

// Bootstrap 6 server-side validation: .is-invalid on control, .invalid-feedback in .form-field.
function setPasswordError(passwordInput, errorElement, text) {
  passwordInput.classList.add("is-invalid");
  passwordInput.setAttribute("aria-invalid", "true");
  errorElement.textContent = text;
}

function clearPasswordError(passwordInput, errorElement) {
  passwordInput.classList.remove("is-invalid");
  passwordInput.removeAttribute("aria-invalid");
  errorElement.textContent = "";
}

function operationErrorText(status) {
  return (
    OPERATION_ERRORS[status] ||
    ("Operation failed (HTTP " + status + ").")
  );
}

async function postOperation(operation, body) {
  return fetch(API + "/" + operation, {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(body),
    ...FETCH_OPTIONS,
    signal: AbortSignal.timeout(OPERATION_FETCH_TIMEOUT_MS)
  });
}

// Close a Bootstrap drawer via the native <dialog> API.
function closeDrawer(drawer) {
  if (typeof drawer.close === "function") {
    drawer.close();
  }
}

async function closeDrawerAndWait(drawer) {
  if (!drawer.open) {
    return;
  }

  await Drawer.getOrCreateInstance(drawer).hide();
}

// Wipe drawer form state: values, checkboxes, validation, gated submits, strength bars.
function resetDrawerForm(drawer) {
  const form = drawer.querySelector("form");
  if (!form) {
    return;
  }

  form.reset();

  for (const input of form.querySelectorAll(".is-invalid")) {
    input.classList.remove("is-invalid");
    input.removeAttribute("aria-invalid");
  }

  for (const feedback of form.querySelectorAll(".invalid-feedback")) {
    feedback.textContent = "";
  }

  for (const [checkboxId, submitId] of CHECKBOX_SUBMIT_PAIRS) {
    const checkbox = $(checkboxId);
    const submit = $(submitId);
    if (checkbox && submit && form.contains(checkbox)) {
      submit.disabled = true;
    }
  }

  if (form.contains($(ID_RESET_CONFIRM))) {
    updateResetSubmit();
  }

  for (const input of form.querySelectorAll('input[type="password"]')) {
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }
}

// Reset every drawer when it closes (native close or Bootstrap hidden event).
for (const drawer of document.querySelectorAll("dialog.drawer")) {
  drawer.addEventListener("close", () => {
    resetDrawerForm(drawer);
  });
  drawer.addEventListener("hidden.bs.drawer", () => {
    resetDrawerForm(drawer);
  });
}

function resetAuthForm(passwordInput, warningInput, errorElement, submitButton) {
  passwordInput.value = "";
  clearPasswordError(passwordInput, errorElement);
  warningInput.checked = false;
  submitButton.disabled = true;
}

function showSuccessToast(operation) {
  const element = $(ID_SUCCESS_TOAST);
  $(ID_SUCCESS_TOAST_MESSAGE).textContent =
    SUCCESS_TOAST_MESSAGES[operation] || "Operation completed";
  Toast.getOrCreateInstance(element, {
    autohide: true,
    delay: SUCCESS_TOAST_DELAY_MS
  }).show();
}

function setStatusTone(element, ok) {
  element.classList.remove("fg-success", "fg-danger");
  element.classList.add(ok ? "fg-success" : "fg-danger");
}

function isStorageNotInitialized(data) {
  return (
    data.is_cipherdir_created === false &&
    data.is_versity_created === false
  );
}

// Priority: not initialized → mounted+running → unmounted → inconsistent.
function storageStateLabel(data) {
  if (isStorageNotInitialized(data)) {
    return STORAGE_NOT_INITIALIZED;
  }

  if (
    data.is_cipherdir_mounted === true &&
    data.is_versity_running === true
  ) {
    return STORAGE_MOUNTED;
  }

  if (data.is_cipherdir_mounted === false) {
    return STORAGE_UNMOUNTED;
  }

  return STORAGE_INCONSISTENT;
}

// Same host as the Service GUI, port from <html data-webgui-port>.
function versityWebguiUrl() {
  const url = new URL(window.location.href);
  url.port = WEBGUI_PORT;
  url.pathname = "/";
  url.search = "";
  url.hash = "";
  return url.toString();
}

// Not initialized → Initialize button; otherwise → operations menu.
// Mounted → hide Mount, show Browse; unmounted → hide Unmount and Browse.
function updateOperationsControls(data) {
  const notInitialized = isStorageNotInitialized(data);
  $(ID_INITIALIZE_OPEN).hidden = !notInitialized;
  $(ID_OPERATIONS_MENU).hidden = notInitialized;

  if (notInitialized) {
    $(ID_BROWSE_VERSITY).hidden = true;
    return;
  }

  const cipherdirMounted = data.is_cipherdir_mounted === true;
  $(ID_MENU_MOUNT).hidden = cipherdirMounted;
  $(ID_MENU_UNMOUNT).hidden = !cipherdirMounted;

  const storageMounted =
    cipherdirMounted && data.is_versity_running === true;
  const browse = $(ID_BROWSE_VERSITY);
  browse.hidden = !storageMounted;
  if (storageMounted) {
    browse.href = versityWebguiUrl();
  }
}

function updateStorageDescription(storageLabel) {
  const text = STORAGE_DESCRIPTIONS[storageLabel];
  if (!text) {
    return;
  }

  $(ID_STORAGE_DESCRIPTION).textContent = text;
}

async function refresh() {
  const sequence = ++poll;

  try {
    const response = await fetch(HEALTH_URL, {
      ...FETCH_OPTIONS,
      signal: AbortSignal.timeout(HEALTH_FETCH_TIMEOUT_MS)
    });

    if (!response.ok) {
      throw new Error("Status request failed");
    }

    const data = await response.json();

    if (
      typeof data.is_watchdog_alive !== "boolean" ||
      typeof data.is_cipherdir_created !== "boolean" ||
      typeof data.is_cipherdir_mounted !== "boolean" ||
      typeof data.is_versity_created !== "boolean" ||
      typeof data.is_versity_running !== "boolean"
    ) {
      throw new Error("Invalid status response");
    }

    if (sequence !== poll) {
      return;
    }

    $(ID_STATE_CHECKED).textContent = new Date().toLocaleTimeString();

    const storageLabel = storageStateLabel(data);
    const storageElement = $(ID_STORAGE_STATE);
    storageElement.textContent = storageLabel;
    setStatusTone(storageElement, storageLabel === STORAGE_MOUNTED);
    updateStorageDescription(storageLabel);

    const watchdogLabel = data.is_watchdog_alive
      ? WATCHDOG_RUNNING
      : WATCHDOG_STOPPED;
    const watchdogElement = $(ID_WATCHDOG_STATE);
    watchdogElement.textContent = watchdogLabel;
    setStatusTone(watchdogElement, watchdogLabel === WATCHDOG_RUNNING);

    updateOperationsControls(data);
  } catch {
    // Leave the last successful values on screen; do not invent fallback copy.
    if (sequence !== poll) {
      return;
    }
  }
}

function bindClearErrorOnInput(passwordInput, errorElement) {
  passwordInput.addEventListener("input", () => {
    clearPasswordError(passwordInput, errorElement);
  });
}

// POST /gocryptfs/init with master_password; 200 on success.
function bindInitOperation() {
  const drawer = $(ID_INIT_DRAWER);
  const form = drawer.querySelector("form");
  const passwordInput = $(ID_INIT_PASSWORD);
  const confirmInput = $(ID_INIT_CONFIRM);
  const warningInput = $(ID_INIT_WARNING);
  const errorElement = $(ID_INIT_ERROR);
  const confirmErrorElement = $(ID_INIT_CONFIRM_ERROR);
  const submitButton = $(ID_INIT_SUBMIT);

  form.addEventListener("submit", async event => {
    event.preventDefault();

    if (busy) {
      return;
    }

    clearPasswordError(passwordInput, errorElement);
    clearPasswordError(confirmInput, confirmErrorElement);

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    if (passwordInput.value !== confirmInput.value) {
      setPasswordError(confirmInput, confirmErrorElement, PASSWORDS_DO_NOT_MATCH);
      return;
    }

    const masterPassword = passwordInput.value;

    busy = true;
    ++poll;
    submitButton.disabled = true;
    passwordInput.disabled = true;
    confirmInput.disabled = true;
    warningInput.disabled = true;

    try {
      const response = await postOperation(OPERATION_INIT, {
        master_password: masterPassword
      });

      if (!response.ok) {
        setPasswordError(
          passwordInput,
          errorElement,
          operationErrorText(response.status)
        );
        return;
      }

      // Drain the credentials body; init does not display them in the GUI.
      await response.json();

      resetAuthForm(passwordInput, warningInput, errorElement, submitButton);
      confirmInput.value = "";
      clearPasswordError(confirmInput, confirmErrorElement);
      closeDrawer(drawer);
      showSuccessToast(OPERATION_INIT);
    } catch {
      setPasswordError(passwordInput, errorElement, OPERATION_NETWORK_ERROR);
    } finally {
      passwordInput.disabled = false;
      confirmInput.disabled = false;
      warningInput.disabled = false;
      submitButton.disabled = !warningInput.checked;
      busy = false;
      await refresh();
    }
  });

  bindClearErrorOnInput(passwordInput, errorElement);
  bindClearErrorOnInput(confirmInput, confirmErrorElement);
}

bindInitOperation();

// POST /gocryptfs/rotate with current + changed master passwords; 204 on success.
function bindRotateOperation() {
  const drawer = $(ID_ROTATE_DRAWER);
  const form = drawer.querySelector("form");
  const passwordInput = $(ID_ROTATE_PASSWORD);
  const newPasswordInput = $(ID_ROTATE_NEW_PASSWORD);
  const confirmInput = $(ID_ROTATE_CONFIRM);
  const warningInput = $(ID_ROTATE_WARNING);
  const errorElement = $(ID_ROTATE_ERROR);
  const newErrorElement = $(ID_ROTATE_NEW_ERROR);
  const confirmErrorElement = $(ID_ROTATE_CONFIRM_ERROR);
  const submitButton = $(ID_ROTATE_SUBMIT);

  form.addEventListener("submit", async event => {
    event.preventDefault();

    if (busy) {
      return;
    }

    clearPasswordError(passwordInput, errorElement);
    clearPasswordError(newPasswordInput, newErrorElement);
    clearPasswordError(confirmInput, confirmErrorElement);

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    if (newPasswordInput.value !== confirmInput.value) {
      setPasswordError(confirmInput, confirmErrorElement, PASSWORDS_DO_NOT_MATCH);
      return;
    }

    const currentMasterPassword = passwordInput.value;
    const changedMasterPassword = newPasswordInput.value;

    busy = true;
    ++poll;
    submitButton.disabled = true;
    passwordInput.disabled = true;
    newPasswordInput.disabled = true;
    confirmInput.disabled = true;
    warningInput.disabled = true;

    try {
      const response = await postOperation(OPERATION_ROTATE, {
        current_master_password: currentMasterPassword,
        changed_master_password: changedMasterPassword
      });

      if (!response.ok) {
        if (response.status === 422) {
          setPasswordError(
            newPasswordInput,
            newErrorElement,
            OPERATION_ERRORS[422]
          );
        } else {
          setPasswordError(
            passwordInput,
            errorElement,
            operationErrorText(response.status)
          );
        }
        return;
      }

      resetAuthForm(passwordInput, warningInput, errorElement, submitButton);
      newPasswordInput.value = "";
      confirmInput.value = "";
      clearPasswordError(newPasswordInput, newErrorElement);
      clearPasswordError(confirmInput, confirmErrorElement);
      closeDrawer(drawer);
      showSuccessToast(OPERATION_ROTATE);
    } catch {
      setPasswordError(passwordInput, errorElement, OPERATION_NETWORK_ERROR);
    } finally {
      passwordInput.disabled = false;
      newPasswordInput.disabled = false;
      confirmInput.disabled = false;
      warningInput.disabled = false;
      submitButton.disabled = !warningInput.checked;
      busy = false;
      await refresh();
    }
  });

  bindClearErrorOnInput(passwordInput, errorElement);
  bindClearErrorOnInput(newPasswordInput, newErrorElement);
  bindClearErrorOnInput(confirmInput, confirmErrorElement);
}

bindRotateOperation();

function formatCredentialValue(value) {
  if (value === null || value === undefined) {
    return "—";
  }
  return String(value);
}

function clearCredentialsDrawer() {
  for (const [id] of CREDENTIAL_FIELDS) {
    $(id).textContent = "";
  }
}

function showCredentialsDrawer(data) {
  for (const [id, key] of CREDENTIAL_FIELDS) {
    $(id).textContent = formatCredentialValue(data[key]);
  }

  Drawer.getOrCreateInstance($(ID_CREDENTIALS_DRAWER)).show();
}

const credentialsDrawer = $(ID_CREDENTIALS_DRAWER);
credentialsDrawer.addEventListener("close", clearCredentialsDrawer);
credentialsDrawer.addEventListener("hidden.bs.drawer", clearCredentialsDrawer);

// POST /gocryptfs/{mount|unmount|reset|reveal} with master_password.
// Optional confirmId: client-side gate (exact RESET) before the request.
// Optional onSuccess: custom success path (reveal); default closes drawer + toast.
function bindAuthOperation(
  operation,
  drawerId,
  passwordId,
  warningId,
  errorId,
  submitId,
  { confirmId = null, onSuccess = null } = {}
) {
  const drawer = $(drawerId);
  const form = drawer.querySelector("form");
  const passwordInput = $(passwordId);
  const warningInput = $(warningId);
  const errorElement = $(errorId);
  const submitButton = $(submitId);
  const confirmInput = confirmId ? $(confirmId) : null;

  form.addEventListener("submit", async event => {
    event.preventDefault();

    if (busy) {
      return;
    }

    clearPasswordError(passwordInput, errorElement);

    if (!form.checkValidity()) {
      form.reportValidity();
      return;
    }

    if (confirmInput && confirmInput.value !== RESET_CONFIRM_WORD) {
      return;
    }

    const masterPassword = passwordInput.value;

    busy = true;
    ++poll;
    submitButton.disabled = true;
    passwordInput.disabled = true;
    warningInput.disabled = true;
    if (confirmInput) {
      confirmInput.disabled = true;
    }

    try {
      const response = await postOperation(operation, {
        master_password: masterPassword
      });

      if (!response.ok) {
        setPasswordError(
          passwordInput,
          errorElement,
          operationErrorText(response.status)
        );
        return;
      }

      resetAuthForm(passwordInput, warningInput, errorElement, submitButton);

      if (onSuccess) {
        await onSuccess(response, drawer);
      } else {
        closeDrawer(drawer);
        showSuccessToast(operation);
      }
    } catch {
      setPasswordError(passwordInput, errorElement, OPERATION_NETWORK_ERROR);
    } finally {
      passwordInput.disabled = false;
      warningInput.disabled = false;
      if (confirmInput) {
        confirmInput.disabled = false;
        updateResetSubmit();
      } else {
        submitButton.disabled = !warningInput.checked;
      }
      busy = false;
      await refresh();
    }
  });

  bindClearErrorOnInput(passwordInput, errorElement);
}

bindAuthOperation(
  OPERATION_MOUNT,
  ID_MOUNT_DRAWER,
  ID_MOUNT_PASSWORD,
  ID_MOUNT_WARNING,
  ID_MOUNT_ERROR,
  ID_MOUNT_SUBMIT
);

bindAuthOperation(
  OPERATION_UNMOUNT,
  ID_UNMOUNT_DRAWER,
  ID_UNMOUNT_PASSWORD,
  ID_UNMOUNT_WARNING,
  ID_UNMOUNT_ERROR,
  ID_UNMOUNT_SUBMIT
);

bindAuthOperation(
  OPERATION_RESET,
  ID_RESET_DRAWER,
  ID_RESET_PASSWORD,
  ID_RESET_WARNING,
  ID_RESET_ERROR,
  ID_RESET_SUBMIT,
  { confirmId: ID_RESET_CONFIRM }
);

bindAuthOperation(
  OPERATION_REVEAL,
  ID_REVEAL_DRAWER,
  ID_REVEAL_PASSWORD,
  ID_REVEAL_WARNING,
  ID_REVEAL_ERROR,
  ID_REVEAL_SUBMIT,
  {
    onSuccess: async (response, drawer) => {
      const data = await response.json();
      await closeDrawerAndWait(drawer);
      showCredentialsDrawer(data);
    }
  }
);

$(ID_REFRESH).addEventListener("click", event => {
  event.preventDefault();
  refresh();
});

refresh();
setInterval(refresh, HEALTH_POLL_INTERVAL_MS);
