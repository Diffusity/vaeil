const prefix = 'vaeil:conversation-draft:';

export function draftKey(owner: string, conversation: string) {
  return prefix + JSON.stringify([owner, conversation]);
}

export function readDraft(key: string) {
  try { return sessionStorage.getItem(key) ?? ''; }
  catch { return ''; }
}

export function writeDraft(key: string, text: string) {
  try {
    if (text) sessionStorage.setItem(key, text);
    else sessionStorage.removeItem(key);
  } catch { /* The composer still works when browser storage is unavailable. */ }
}

export function forgetDrafts() {
  try {
    for (const key of Object.keys(sessionStorage)) {
      if (key.startsWith(prefix)) sessionStorage.removeItem(key);
    }
  } catch { /* Browser storage is unavailable. */ }
}
