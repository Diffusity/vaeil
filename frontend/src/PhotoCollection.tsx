import { useEffect, useRef, useState } from 'react';
import './photos.css';

type Upload = { key: string; file: File; status: 'uploading' | 'retry' | 'rejected' };

export function PhotoCollection({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [photos, setPhotos] = useState<string[] | null>(null);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const scope = useRef<AbortController | null>(null);
  const [primary, setPrimary] = useState<string | null>(null);
  const [viewed, setViewed] = useState<string | null>(null);
  const [revisions, setRevisions] = useState<Record<string, number>>({});
  const [saving, setSaving] = useState(false);
  const [editError, setEditError] = useState('');
  const [confirmRemoval, setConfirmRemoval] = useState(false);
  const viewer = useRef<HTMLDialogElement>(null);
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    scope.current = controller;
    setLoadFailed(false);
    async function load() {
      try {
        const response = await fetch('/api/me/photos', { signal: controller.signal });
        if (controller.signal.aborted) return;
        if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
        if (!response.ok) throw new Error('Collection unavailable');
        const { photos: ids, primary_photo_id: primaryId } = await response.json();
        if (!Array.isArray(ids) || !ids.every(id => typeof id === 'string' && id.length > 0)) {
          throw new Error('Invalid collection');
        }
        if (primaryId !== null && !ids.includes(primaryId)) throw new Error('Invalid primary photo');
        if (!controller.signal.aborted) { setPhotos(ids); setPrimary(primaryId); }
      } catch { if (!controller.signal.aborted) setLoadFailed(true); }
    }
    void load();
    return () => controller.abort();
  }, [attempt, onSessionExpired]);

  async function upload(tile: Upload) {
    const signal = scope.current?.signal;
    if (!signal || signal.aborted) return;
    function updateStatus(status: Upload['status']) {
      setUploads(pending => pending.map(item => item.key === tile.key ? { ...item, status } : item));
    }
    updateStatus('uploading');
    try {
      const response = await fetch('/api/me/photos', {
        method: 'POST', signal, body: tile.file,
        headers: { 'Content-Type': tile.file.type, 'Idempotency-Key': tile.key }
      });
      if (signal.aborted) return;
      if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
      if ([400, 409, 410, 413, 415].includes(response.status)) {
        updateStatus('rejected');
        return;
      }
      if (!response.ok) throw new Error('Upload failed');
      const { photo_id: id } = await response.json();
      if (typeof id !== 'string' || !id.length) throw new Error('Invalid upload');
      if (signal.aborted) return;
      setPhotos(current => [...new Set([...(current ?? []), id])]);
      setUploads(pending => pending.filter(item => item.key !== tile.key));
    } catch {
      if (!signal.aborted) updateStatus('retry');
    }
  }

  function add(files: FileList | null) {
    const tiles = Array.from(files ?? [], (file): Upload => ({ key: crypto.randomUUID(), file, status: 'uploading' }));
    setUploads(pending => [...pending, ...tiles]);
    for (const tile of tiles) void upload(tile);
  }

  function imageUrl(id: string) {
    const path = '/api/me/photos/' + encodeURIComponent(id);
    return revisions[id] ? path + '?revision=' + revisions[id] : path;
  }

  async function edit(action: 'primary' | 'replace' | 'remove', file?: File) {
    const signal = scope.current?.signal;
    if (viewed === null || saving || !signal || signal.aborted) return;
    setSaving(true);
    setEditError('');
    try {
      const path = '/api/me/photos/' + encodeURIComponent(viewed);
      const response = await fetch(action === 'primary' ? path + '/primary' : path, {
        signal, method: action === 'remove' ? 'DELETE' : 'PUT',
        ...(file ? { body: file, headers: { 'Content-Type': file.type } } : {})
      });
      if (signal.aborted) return;
      if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
      if (!response.ok && !(action === 'remove' && response.status === 404)) throw new Error('Photo update failed');
      if (action === 'primary') setPrimary(viewed);
      if (action === 'replace') setRevisions(current => ({ ...current, [viewed]: (current[viewed] ?? 0) + 1 }));
      if (action === 'remove') {
        viewer.current?.close();
        setPhotos(current => current?.filter(id => id !== viewed) ?? []);
        setPrimary(current => current === viewed ? null : current);
        picker.current?.focus();
      }
    } catch {
      if (!signal.aborted) setEditError(action === 'replace'
        ? 'Couldn’t replace this photo. Choose a valid JPEG or PNG and try again.'
        : 'Couldn’t update this photo. Please try again.');
    } finally { if (!signal.aborted) setSaving(false); }
  }

  function inspect(id: string) {
    setViewed(id);
    setEditError('');
    setConfirmRemoval(false);
    viewer.current?.showModal();
  }

  return <section className="private-photos" aria-labelledby="photos-heading">
    <h2 id="photos-heading">Private photos</h2>
    {loadFailed ? <p role="alert">Couldn’t load your photos. <button onClick={() => setAttempt(n => n + 1)}>Retry collection</button></p>
      : photos === null ? <p>Loading photos…</p> : <>
        <p aria-live="polite">{Math.min(photos.length, 6)} of 6 photos uploaded
          {photos.length > 6 && <> · {photos.length} in your collection</>}</p>
        <label className="photo-picker">Add photos<input ref={picker} type="file" accept="image/jpeg,image/png" multiple
          onChange={event => { add(event.currentTarget.files); event.currentTarget.value = ''; }} /></label>
        <p className="photo-hint">JPEG or PNG, up to 8 MiB each.</p>
        <ul className="photo-grid">{photos.map((id, index) => <li key={id}>
          <button type="button" className="photo-thumbnail" aria-label={'View private photo ' + (index + 1)}
            onClick={() => inspect(id)}><img src={imageUrl(id)} alt={'Private photo ' + (index + 1)} /></button>
          {primary === id && <small>Primary photo</small>}
        </li>)}{uploads.map(tile => <li key={tile.key} className="photo-pending">
          <span>{tile.file.name}</span>
          {tile.status === 'uploading' ? <small>Uploading…</small> : <>
            {tile.status === 'retry' ? <button onClick={() => void upload(tile)}>Retry {tile.file.name}</button>
              : <small>This upload could not be completed. Choose a photo again.</small>}
            <button onClick={() => setUploads(pending => pending.filter(item => item.key !== tile.key))}>Dismiss {tile.file.name}</button>
          </>}
        </li>)}</ul>
        <dialog ref={viewer} className="photo-viewer" aria-labelledby="photo-viewer-heading"
          onCancel={event => { if (saving) event.preventDefault(); }} onClose={() => setViewed(null)}>
          {viewed && <>
            <header><h3 id="photo-viewer-heading">Photo details</h3>
              <button type="button" disabled={saving} onClick={() => viewer.current?.close()}>Close</button></header>
            <img src={imageUrl(viewed)} alt="Full-size private photo" />
            {primary === viewed ? <p>Primary photo</p> :
              <button disabled={saving} onClick={() => void edit('primary')}>Make primary</button>}
            <label className="photo-picker">Replace photo<input type="file" disabled={saving} accept="image/jpeg,image/png"
              onChange={event => {
                const file = event.currentTarget.files?.[0];
                if (file) void edit('replace', file);
                event.currentTarget.value = '';
              }} /></label>
            {confirmRemoval ? <div>
              <p>Remove this photo from your collection?</p>
              <button disabled={saving} onClick={() => setConfirmRemoval(false)}>Keep photo</button>{' '}
              <button disabled={saving} onClick={() => void edit('remove')}>Confirm removal</button>
            </div> : <button disabled={saving} onClick={() => setConfirmRemoval(true)}>Remove photo</button>}
            {editError && <p role="alert">{editError}</p>}
          </>}
        </dialog>
      </>}
  </section>;
}
