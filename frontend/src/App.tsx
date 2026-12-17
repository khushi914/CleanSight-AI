import { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  Camera,
  MapPin,
  UploadCloud
} from 'lucide-react';

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

type Detection = {
  object: string;
  object_confidence: number;
  material: string;
  material_confidence: number;
  bbox: number[];
};

type AIResult = {
  configured: boolean;
  message: string;
  detections: Detection[];
  device?: string;
};

type Report = {
  id: number;
  title: string;
  description: string;
  category: string;
  latitude: number | null;
  longitude: number | null;
  image_url: string;
  severity: number;
  priority: string;
  status: string;
  created_at: string;
  ai_results?: AIResult | null;
};

export default function App() {
  const [reports, setReports] = useState<Report[]>([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [category, setCategory] = useState('Unclassified');
  const [image, setImage] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');

  async function load() {
    try {
      const r = await fetch(API + '/api/reports');

      if (!r.ok) throw Error();

      setReports(await r.json());
      setError('');

    } catch {
      setError('Backend not connected. Start FastAPI using README instructions.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  const stats = useMemo(() => ({
    all: reports.length,
    open: reports.filter(
      x => !['Cleaned', 'Verified Complete'].includes(x.status)
    ).length,
    high: reports.filter(
      x => ['High', 'Critical'].includes(x.priority)
    ).length,
    done: reports.filter(
      x => x.status === 'Verified Complete'
    ).length
  }), [reports]);

  function choose(f?: File) {
    if (!f) return;

    if (f.size === 0) {
      setError('This image is empty. Please select another image.');
      setImage(null);
      setPreview('');
      return;
    }

    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) {
      setError('Please select a JPG, PNG or WEBP image.');
      return;
    }

    setError('');
    setImage(f);
    setPreview(URL.createObjectURL(f));
  }

  function location() {
    navigator.geolocation?.getCurrentPosition(
      p => {
        setLat(String(p.coords.latitude));
        setLon(String(p.coords.longitude));
      },
      () => setError(
        'Location permission denied. You can still submit without GPS.'
      )
    );
  }

  // Submit report and automatically run AI analysis
  async function submit(e: React.FormEvent) {
    e.preventDefault();

    if (!image || !title.trim()) {
      setError('Enter a title and choose an image.');
      return;
    }

    setBusy(true);
    setError('');

    const d = new FormData();

    d.append('title', title);
    d.append('description', description);
    d.append('category', category);
    d.append('image', image);

    if (lat) d.append('latitude', lat);
    if (lon) d.append('longitude', lon);

    try {
      const r = await fetch(API + '/api/reports', {
        method: 'POST',
        body: d
      });

      const v = await r.json();

      if (!r.ok) {
        throw Error(v.detail || 'Report submission failed');
      }

      setReports(p => [v, ...p]);

      setTitle('');
      setDescription('');
      setCategory('Unclassified');
      setImage(null);
      setPreview('');
      setLat('');
      setLon('');

    } catch (e) {
      setError(
        e instanceof Error ? e.message : 'Request failed'
      );
    } finally {
      setBusy(false);
    }
  }

  // Update report status
  async function status(id: number, s: string) {
    const r = await fetch(
      `${API}/api/reports/${id}/status`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ status: s })
      }
    );

    if (r.ok) {
      const v = await r.json();

      setReports(p =>
        p.map(x => x.id === id ? v : x)
      );
    }
  }

  return (
    <div className="shell">

      <aside>

        <div className="brand">
          <b>♻</b> CleanSight <i>AI</i>
        </div>

        <small>WORKSPACE</small>

        <a className="selected">
          <Activity /> Overview
        </a>

        <a href="#report">
          <Camera /> Report waste
        </a>

        <a href="#incidents">
          <MapPin /> Incidents
        </a>

        <div className="sidefoot">
          ● Local development
          <br />
          <span>Smart city waste intelligence</span>
        </div>

      </aside>

      <main>

        <header>
          <div>
            <small>SMART CITY / WASTE INTELLIGENCE</small>
            <h1>Waste monitoring overview</h1>
          </div>

          <label>● SYSTEM WORKSPACE</label>
        </header>

        <section className="hero">

          <div>
            <small>AI-POWERED ENVIRONMENTAL MONITORING</small>

            <h2>
              Cleaner streets start
              <br />
              with <em>better intelligence.</em>
            </h2>

            <p>
              Report waste, review priority levels and follow cleanup progress.
            </p>

            <a href="#report">Create a report ↗</a>
          </div>

          <div className="hero-symbol">♻</div>

        </section>

        {error && <div className="error">{error}</div>}

        <section className="stats">

          {[
            ['Total reports', stats.all, 'green'],
            ['Open incidents', stats.open, 'yellow'],
            ['High / critical', stats.high, 'red'],
            ['Verified cleanups', stats.done, 'blue']
          ].map(x => (

            <div className="stat" key={String(x[0])}>

              <small>{x[0]}</small>

              <b>{x[1]}</b>

              <span className={String(x[2])}>● LIVE</span>

            </div>

          ))}

        </section>

        <section className="columns">

          {/* Report form */}

          <div className="card" id="report">

            <div className="heading">

              <div>
                <small>CITIZEN PORTAL</small>
                <h3>Report a waste location</h3>
              </div>

              <label>NEW REPORT</label>

            </div>

            <form onSubmit={submit}>

              <label>Report title</label>

              <input
                value={title}
                onChange={e => setTitle(e.target.value)}
                placeholder="e.g. Waste pile near bus stop"
              />

              <label>Waste category</label>

              <select
                value={category}
                onChange={e => setCategory(e.target.value)}
              >

                {[
                  'Unclassified',
                  'Plastic',
                  'Paper',
                  'Metal',
                  'Glass',
                  'Biological',
                  'Battery',
                  'Cardboard',
                  'Clothes',
                  'Shoes',
                  'Trash'
                ].map(x => (
                  <option key={x}>{x}</option>
                ))}

              </select>

              <label>Description</label>

              <textarea
                rows={3}
                value={description}
                onChange={e => setDescription(e.target.value)}
                placeholder="Describe the location and amount..."
              />

              <label>Waste image</label>

              <label className="upload">

                {preview
                  ? <img src={preview} alt="Selected waste" />
                  : <>
                    <UploadCloud />
                    <b>Choose an image</b>
                    <small>JPG, PNG or WEBP</small>
                  </>
                }

                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={e => choose(e.target.files?.[0])}
                />

              </label>

              <div className="loc">

                <span>
                  <MapPin size={15} />

                  {lat
                    ? `${Number(lat).toFixed(4)}, ${Number(lon).toFixed(4)}`
                    : 'GPS location not added'
                  }

                </span>

                <button
                  type="button"
                  className="outline"
                  onClick={location}
                >
                  Use my location
                </button>

              </div>

              <div className="actions">

                <button
                  className="submit"
                  disabled={busy}
                >
                  {busy
                    ? 'AI analyzing image...'
                    : 'Submit report ↗'
                  }
                </button>

              </div>

              {busy && (
                <p className="notice">
                  Please wait. YOLOv8 and ResNet50 are analyzing your image.
                </p>
              )}

            </form>

          </div>

          {/* Recent incidents */}

          <div className="card" id="incidents">

            <div className="heading">

              <div>
                <small>FIELD ACTIVITY</small>
                <h3>Recent incidents</h3>
              </div>

              <label>{reports.length} REPORTS</label>

            </div>

            {loading
              ? <p>Loading reports...</p>

              : reports.length === 0
                ? (
                  <div className="empty">
                    <b>♻</b>
                    <strong>No reports yet</strong>
                    <span>Create your first waste report.</span>
                  </div>
                )

                : (

                  <div className="list">

                    {reports.map(r => (

                      <article key={r.id}>

                        <img
                          src={
                            r.image_url.startsWith('http')
                              ? r.image_url
                              : `${API}${r.image_url}`
                          }
                          alt={r.title}
                        />

                        <div className="detail">

                          <b>{r.title}</b>

                          <small>
                            {r.category} ·
                            {' '}
                            {new Date(
                              r.created_at + 'Z'
                            ).toLocaleString()}
                          </small>

                          <div>
                            <span className={
                              'priority ' + r.priority.toLowerCase()
                            }>
                              {r.priority} · {r.severity}/100
                            </span>
                          </div>

                          <select
                            value={r.status}
                            onChange={e => status(r.id, e.target.value)}
                          >

                            {[
                              'Reported',
                              'Verified',
                              'Assigned',
                              'In Progress',
                              'Cleaned',
                              'Verified Complete'
                            ].map(s => (
                              <option key={s}>{s}</option>
                            ))}

                          </select>

                          {/* AI predictions */}

                          {r.ai_results && (

                            <div className="ai-results">

                              <strong>🤖 AI Analysis</strong>

                              <small>
                                {r.ai_results.message}
                              </small>

                              {r.ai_results.configured &&
                                r.ai_results.detections.length > 0
                                ? r.ai_results.detections.map((d, index) => (

                                  <div className="detection" key={index}>

                                    <b>Detected object: {d.object}</b>

                                    <small>
                                      YOLOv8 confidence:
                                      {' '}
                                      {(d.object_confidence * 100).toFixed(1)}%
                                    </small>

                                    <b>ResNet50 prediction: {d.material}</b>

                                    <small>
                                      Classification confidence:
                                      {' '}
                                      {(d.material_confidence * 100).toFixed(1)}%
                                    </small>

                                  </div>

                                ))

                                : r.ai_results.configured
                                  ? <small>No waste objects detected.</small>
                                  : <small>AI analysis was unsuccessful.</small>
                              }

                              {r.ai_results.device && (
                                <small>
                                  Processing device: {r.ai_results.device}
                                </small>
                              )}

                            </div>

                          )}

                          {!r.ai_results && (
                            <small>AI analysis not available for this older report.</small>
                          )}

                        </div>

                      </article>

                    ))}

                  </div>

                )
            }

          </div>

        </section>

        <footer>
          CleanSight AI
          <span>Research-inspired full-stack prototype</span>
        </footer>

      </main>

    </div>
  );
}