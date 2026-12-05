import { useEffect, useRef, useState } from 'react';
import './photos.css';

type Upload = { key: string; file: File; failed: boolean };

export function PhotoCollection({ onSessionExpired }: { onSessionExpired: () => void }) {
  const [photos, setPhotos] = useState<string[] | null>(null);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const scope = useRef<AbortController | null>(null);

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
        const { photos: ids } = await response.json();
        if (!Array.isArray(ids) || !ids.every(id => typeof id === 'string' && id.length > 0)) {
          throw new Error('Invalid collection');
        }
        if (!controller.signal.aborted) setPhotos(ids);
      } catch { if (!controller.signal.aborted) setLoadFailed(true); }
    }
    void load();
    return () => controller.abort();
  }, [attempt, onSessionExpired]);

  async function upload(tile: Upload) {
    const signal = scope.current?.signal;
    if (!signal || signal.aborted) return;
    setUploads(pending => pending.map(item => item.key === tile.key ? { ...item, failed: false } : item));
    try {
      const response = await fetch('/api/me/photos', {
        method: 'POST', signal, body: tile.file,
        headers: { 'Content-Type': tile.file.type, 'Idempotency-Key': tile.key }
      });
      if (signal.aborted) return;
      if (response.status === 401 || response.status === 403) { onSessionExpired(); return; }
      if (!response.ok) throw new Error('Upload failed');
      const { photo_id: id } = await response.json();
      if (typeof id !== 'string' || !id.length) throw new Error('Invalid upload');
      if (signal.aborted) return;
      setPhotos(current => [...new Set([...(current ?? []), id])]);
      setUploads(pending => pending.filter(item => item.key !== tile.key));
    } catch {
      if (!signal.aborted) setUploads(pending => pending.map(item => item.key === tile.key ? { ...item, failed: true } : item));
    }
  }

  function add(files: FileList | null) {
    const tiles = Array.from(files ?? [], file => ({ key: crypto.randomUUID(), file, failed: false }));
    setUploads(pending => [...pending, ...tiles]);
    for (const tile of tiles) void upload(tile);
  }

  return <section className="private-photos" aria-labelledby="photos-heading">
    <h2 id="photos-heading">Private photos</h2>
    {loadFailed ? <p role="alert">Couldn’t load your photos. <button onClick={() => setAttempt(n => n + 1)}>Retry collection</button></p>
      : photos === null ? <p>Loading photos…</p> : <>
        <p aria-live="polite">{photos.length} of 6 photos uploaded</p>
        <label className="photo-picker">Add photos<input type="file" accept="image/jpeg,image/png" multiple
          onChange={event => { add(event.currentTarget.files); event.currentTarget.value = ''; }} /></label>
        <p className="photo-hint">JPEG or PNG, up to 8 MiB each.</p>
        <ul className="photo-grid">{photos.map((id, index) => <li key={id}>
          <img src={'/api/me/photos/' + encodeURIComponent(id)} alt={'Private photo ' + (index + 1)} />
        </li>)}{uploads.map(tile => <li key={tile.key} className="photo-pending">
          <span>{tile.file.name}</span>
          {tile.failed ? <button onClick={() => void upload(tile)}>Retry {tile.file.name}</button> : <small>Uploading…</small>}
        </li>)}</ul>
      </>}
  </section>;
}
