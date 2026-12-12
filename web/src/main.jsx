import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity, ArrowDownToLine, ChartNoAxesCombined, Clock3, Database, Gauge, Globe2,
  LayoutDashboard, Network, Plane, Radio, TriangleAlert,
} from 'lucide-react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import L from 'leaflet';
import { feature } from 'topojson-client';
import world from 'world-atlas/land-110m.json';
import '@fontsource/dm-sans/400.css';
import '@fontsource/dm-sans/600.css';
import '@fontsource/dm-sans/700.css';
import '@fontsource/geist-mono/400.css';
import 'leaflet/dist/leaflet.css';
import './style.css';

const pages = [
  ['overview', 'Vue d’ensemble', LayoutDashboard, 'Indicateurs de trafic et de ponctualité'],
  ['traffic', 'Trafic', ChartNoAxesCombined, 'Volumes par période, pays de départ, aéroport et compagnie'],
  ['delays', 'Retards', Clock3, 'Ponctualité des vols et répartition des retards à l’arrivée'],
  ['prediction', 'Prédiction', Gauge, 'Estimation expérimentale d’un retard à l’arrivée'],
  ['live', 'Observations', Radio, 'Positions ADS-B et fenêtres Spark de cinq minutes'],
  ['network', 'Réseau', Network, 'Liaisons orientées et connectivité des aéroports'],
  ['quality', 'Qualité des données', Database, 'Provenance, rejets et correspondances des aéroports'],
];
const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
const fmt = (value, suffix = '') => value == null ? '—' : number.format(value) + suffix;
const dateLabel = value => value ? new Date(value).toLocaleDateString('fr-FR', { timeZone: 'UTC' }) : '—';
const stamp = value => value ? new Date(value).toLocaleString('fr-FR', { timeZone: 'UTC' }) + ' UTC' : '—';

async function api(path, options) {
  let response;
  try {
    const timeout = AbortSignal.timeout(25000);
    const signal = options?.signal ? AbortSignal.any([options.signal, timeout]) : timeout;
    response = await fetch('/api/v1/' + path, { ...options, signal });
  } catch (error) {
    if (options?.signal?.aborted) throw error;
    throw new Error('Le serveur ne répond pas. Réessayez après avoir vérifié le service local.');
  }
  const body = await response.json().catch(() => {
    throw new Error('Réponse inattendue du serveur (HTTP ' + response.status + ').');
  });
  if (!response.ok) {
    throw new Error(typeof body.detail === 'string' ? body.detail : 'Vérifiez les valeurs saisies.');
  }
  return body;
}

function useApi(path, refresh = 0) {
  const [result, setResult] = useState({ loading: true });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    const load = async () => {
      try {
        const data = await api(path, { signal: controller.signal });
        setResult(previous => previous.path === path && JSON.stringify(previous.data) === JSON.stringify(data)
          ? { ...previous, error: undefined } : { data, path });
      } catch (error) {
        if (!controller.signal.aborted) setResult(previous => previous.path === path
          ? { ...previous, error: error.message } : { error: error.message, path });
      }
    };
    load();
    const timer = refresh ? setInterval(load, refresh) : null;
    return () => {
      controller.abort();
      if (timer) clearInterval(timer);
    };
  }, [path, refresh]);
  return result.path === path ? result : { loading: true };
}

function Status({ result }) {
  return result.error
    ? <p className="notice" role="alert"><TriangleAlert size={17}/>{result.error}</p>
    : <div className="loading" role="status"><span>Chargement…</span><i/><i/><i/></div>;
}

function Panel({ title, caption, action, children, className = '' }) {
  return <section className={'panel ' + className}>
    <div className="panel-head"><div><h2>{title}</h2>{caption && <p>{caption}</p>}</div>{action}</div>
    {children}
  </section>;
}

function Metric({ label, value, detail, icon: Icon, color = '' }) {
  return <article className="metric">
    <div className="metric-top"><span>{label}</span><i className={color}><Icon size={18}/></i></div>
    <strong>{value}</strong><small>{detail}</small>
  </article>;
}

function Table({ rows, columns }) {
  if (!rows.length) return <p className="empty">Aucun résultat pour cette sélection.</p>;
  return <div className="table-scroll"><table>
    <thead><tr>{columns.map(([key, label]) => <th key={key}>{label}</th>)}</tr></thead>
    <tbody>{rows.map((row, index) => <tr key={index}>
      {columns.map(([key, , render]) => <td key={key}>{render ? render(row[key], row) : row[key] ?? '—'}</td>)}
    </tr>)}</tbody>
  </table></div>;
}

function MapView({ routes, points, trajectories, onAirport, onPoint }) {
  const host = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);
  const fittedBounds = useRef(false);
  useEffect(() => {
    const map = L.map(host.current, { scrollWheelZoom: false, zoomSnap: .5, zoomAnimation: false }).setView([38, -25], 3);
    L.geoJSON(feature(world, world.objects.land), {
      interactive: false, style: { color: '#7c9ab2', weight: 1, fillColor: '#cadce7', fillOpacity: 1 },
      attribution: '<a href="https://www.naturalearthdata.com/">Natural Earth</a>',
    }).addTo(map);
    L.control.scale({imperial:false}).addTo(map);
    mapRef.current = map;
    layerRef.current = L.featureGroup().addTo(map);
    return () => {
      map.stop();
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
      fittedBounds.current = false;
    };
  }, []);
  useEffect(() => {
    const map = mapRef.current;
    const layer = layerRef.current;
    if (!map || !layer) return;
    layer.clearLayers();
    const visible = new Set();
    function label(text) {
      const node = document.createElement('span');
      node.textContent = text;
      return node;
    }
    for (const route of routes || []) {
      const { origin, destination, origin_lat, origin_lon, destination_lat, destination_lon, weight } = route;
      if ([origin_lat, origin_lon, destination_lat, destination_lon].some(value => value == null)) continue;
      const from = [origin_lat, origin_lon];
      const to = [destination_lat, destination_lon];
      const adjusted = [...to];
      if (Math.abs(to[1] - from[1]) > 180) adjusted[1] += to[1] > from[1] ? -360 : 360;
      L.polyline([from, adjusted], { color: '#3179ff', opacity: .65, weight: 2 })
        .bindTooltip(label(origin + ' → ' + destination + ' · ' + fmt(weight) + ' vols')).addTo(layer);
      for (const [code, point] of [[origin, from], [destination, adjusted]]) {
        const key = code + point[1];
        if (visible.has(key)) continue;
        visible.add(key);
        L.circleMarker(point, { radius: 4, color: '#c8e1ff', weight: 1, fillColor: '#356eff', fillOpacity: 1 })
          .bindTooltip(label(code)).on('click', () => onAirport?.(code)).addTo(layer);
      }
    }
    for (const track of trajectories || []) {
      const ordered = [...track].sort((a, b) => String(a.event_time).localeCompare(String(b.event_time)));
      if (ordered.length > 1) L.polyline(ordered.map(point => [point.latitude, point.longitude]),
        { color:'#ffbb63', opacity:.8, weight:2, dashArray:'5 5' }).addTo(layer);
    }
    for (const point of points || []) {
      const title = (point.callsign?.trim() || point.icao24) + ' · ' + fmt(point.altitude, ' m') + ' · '
        + fmt(point.velocity, ' m/s') + ' · Cap ' + fmt(point.heading, '°');
      const popup = document.createElement('div');
      popup.textContent = [point.callsign?.trim() || point.icao24, point.origin_country,
        point.on_ground ? 'Au sol' : point.on_ground === false ? 'En vol' : null,
        fmt(point.altitude, ' m'), fmt(point.velocity, ' m/s'), fmt(point.heading, '°'), stamp(point.event_time)].filter(Boolean).join(' · ');
      const bearing = document.createElement('span');
      bearing.className = 'aircraft-symbol';
      bearing.textContent = Number.isFinite(point.heading) ? '▲' : '●';
      bearing.style.transform = 'rotate(' + (point.heading || 0) + 'deg)';
      L.marker([point.latitude, point.longitude], {
        title, icon: L.divIcon({ className: 'aircraft-marker', html: bearing, iconSize: [18, 18], iconAnchor: [9, 9] }),
      }).addTo(layer).bindTooltip(label(title)).bindPopup(popup).on('click', () => onPoint?.(point));
    }
    if (layer.getLayers().length && !fittedBounds.current) {
      map.fitBounds(layer.getBounds(), { padding: [25, 25], maxZoom: 7 });
      fittedBounds.current = true;
    }
  }, [routes, points, trajectories, onAirport, onPoint]);
  return <div className="map" ref={host} aria-label={routes ? 'Carte interactive des liaisons' : 'Carte interactive des aéronefs'}/>;
}

const axis = { fill: '#9baec8', fontSize: 12 };
const tooltip = { background: '#121e30', border: '1px solid #293d56', borderRadius: 9, color: '#f2f6fc' };

function Timeline({ rows, field = 'flights' }) {
  if (!rows.length) return <p className="empty">Aucune donnée dans cette période.</p>;
  const data = [...rows].reverse().map(row => ({
    ...row, label: (row.day || row.period).substring(5).replace(/^0/, ''),
  }));
  return <div className="chart">
    <ResponsiveContainer width="100%" height="100%">
      <AreaChart data={data} margin={{ top: 12, right: 12, bottom: 4, left: 4 }}>
        <defs><linearGradient id="fill-series" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="#5488ff" stopOpacity={.42}/>
          <stop offset="100%" stopColor="#5488ff" stopOpacity={.03}/>
        </linearGradient></defs>
        <CartesianGrid stroke="#233249" vertical={false}/>
        <XAxis dataKey="label" tick={axis} axisLine={false} tickLine={false} minTickGap={20}/>
        <YAxis tick={axis} width={48} axisLine={false} tickLine={false} tickFormatter={value => fmt(value)}/>
        <Tooltip contentStyle={tooltip} labelFormatter={(_, items) => items?.[0]?.payload?.day || items?.[0]?.payload?.period}
          formatter={value => [fmt(value, field === 'delay_rate' ? ' %' : ''), field === 'delay_rate' ? 'Taux de retard' : 'Vols']}/>
        <Area type="monotone" dataKey={field} stroke="#669bff" strokeWidth={2.5} fill="url(#fill-series)" isAnimationActive={false}/>
      </AreaChart>
    </ResponsiveContainer>
  </div>;
}

function withQuery(path, filter, extra = {}) {
  const params = new URLSearchParams({ ...filter, ...extra });
  for (const [key, value] of [...params]) if (!value) params.delete(key);
  return path + '?' + params;
}

const trafficColumns = [
  ['period', 'Groupe'], ['flights', 'Vols', fmt], ['delayed', 'Retards', fmt],
  ['delay_rate', 'Taux de retard', value => fmt(value, ' %')], ['cancelled', 'Annulations', fmt],
].map(([key, label, render]) => [key, label, render === fmt ? value => fmt(value) : render]);

function Paged({ result, page, setPage, columns }) {
  if (!result.data) return <Status result={result}/>;
  return <>
    <Table rows={result.data.items} columns={columns}/>
    <div className="pagination">
      <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Précédent</button>
      <span>Page {page}</span>
      <button disabled={!result.data.has_more} onClick={() => setPage(page + 1)}>Suivant</button>
    </div>
  </>;
}

function Overview({ filter }) {
  const overview = useApi(withQuery('overview', filter));
  const traffic = useApi(withQuery('traffic', filter, { limit: 60 }));
  const routes = useApi(withQuery('routes', filter, { limit: 10 }));
  const airlines = useApi(withQuery('airlines/performance', filter, { limit: 6, include_median: 'false' }));
  if (!overview.data) return <Status result={overview}/>;
  const data = overview.data;
  return <>
    <p className="freshness">Calcul Spark du {stamp(data.computed_at)}</p>
    <div className="metrics">
      <Metric label="Vols recensés" value={fmt(data.flights)} detail={dateLabel(data.first_day) + ' au ' + dateLabel(data.last_day)} icon={Plane}/>
      <Metric label="Aéroports" value={fmt(data.airports)} detail={fmt(data.carriers) + ' compagnies déclarantes'} icon={Globe2} color="mint"/>
      <Metric label="Taux de retard" value={fmt(data.delay_rate, ' %')} detail={fmt(data.known_delay) + ' retards renseignés'} icon={Clock3} color="amber"/>
      <Metric label="Vols annulés" value={fmt(data.cancelled)} detail={fmt(data.cancellation_rate, ' %') + ' des statuts connus'} icon={TriangleAlert} color="pink"/>
    </div>
    <div className="split">
      <Panel title="Trafic quotidien" caption="Nombre de vols · jusqu’à 60 jours">
        {traffic.data ? <Timeline rows={traffic.data.items}/> : <Status result={traffic}/>}
      </Panel>
      <Panel title="Compagnies principales" caption="Classement par nombre de vols">
        {airlines.data ? <div className="ranking">
          {airlines.data.items.length ? airlines.data.items.map(row => <div className="rank" key={row.carrier}>
            <b>{row.carrier}</b><progress max={airlines.data.items[0].flights} value={row.flights}/><span>{fmt(row.flights)}</span>
          </div>) : <p className="empty">Aucun vol.</p>}
        </div> : <Status result={airlines}/>}
      </Panel>
    </div>
    <Panel title="Principales liaisons" caption="Dix trajets historiques les plus fréquentés">
      {routes.data ? (routes.data.items.length ? <MapView routes={routes.data.items}/> : <p className="empty">Aucune liaison pour ces filtres.</p>) : <Status result={routes}/>}
    </Panel>
  </>;
}

function Traffic({ filter }) {
  const [group, setGroup] = useState('day');
  const [page, setPage] = useState(1);
  const result = useApi(withQuery('traffic', filter, { by: group, page, limit: 31 }));
  const airport = useApi(filter.airport ? withQuery('airports/' + filter.airport + '/traffic', filter, { limit: 31 }) : null);
  return <>
    {result.data && ['day', 'month'].includes(group) && <Panel title="Évolution du trafic"><Timeline rows={result.data.items}/></Panel>}
    <Panel title="Volumes détaillés" action={<label>Grouper par <select value={group} onChange={event => {
      setGroup(event.target.value); setPage(1);
    }}>{Object.entries({ day: 'Jour', month: 'Mois', country: 'Pays de départ', origin: 'Départ',
      destination: 'Arrivée', carrier: 'Compagnie' }).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>}>
      <Paged result={result} page={page} setPage={setPage} columns={trafficColumns}/>
    </Panel>
    {filter.airport && <Panel title={'Départs et arrivées · ' + filter.airport}>
      {airport.data ? <Table rows={airport.data.items} columns={[
        ['day', 'Date', dateLabel], ['departures', 'Départs'], ['arrivals', 'Arrivées'],
      ]}/> : <Status result={airport}/>}
    </Panel>}
  </>;
}

function Delays({ filter }) {
  const summary = useApi(withQuery('delays', filter, { limit: 60 }));
  const [page, setPage] = useState(1);
  const airlines = useApi(withQuery('airlines/performance', filter, { page }));
  const labels = { early: 'En avance', under15: '0–14 min', under30: '15–29 min', under60: '30–59 min', over60: '60 min et +' };
  return <>
    {summary.data ? <div className="split">
      <Panel title="Taux de retard" caption="Arrivée retardée d’au moins 15 minutes"><Timeline rows={summary.data.items} field="delay_rate"/></Panel>
      <Panel title="Distribution des retards" caption="Vols avec retard à l’arrivée renseigné">
        <div className="chart"><ResponsiveContainer width="100%" height="100%">
          <BarChart data={Object.entries(summary.data.distribution).map(([key, flights]) => ({ label: labels[key], flights }))}>
            <CartesianGrid stroke="#233249" vertical={false}/>
            <XAxis dataKey="label" tick={axis} interval={0} tickLine={false}/>
            <YAxis tick={axis} tickLine={false} width={45}/>
            <Tooltip contentStyle={tooltip} formatter={value => [fmt(value), 'Vols']}/>
            <Bar dataKey="flights" fill="#669bff" radius={[4, 4, 0, 0]} isAnimationActive={false}/>
          </BarChart>
        </ResponsiveContainer></div>
      </Panel>
    </div> : <Status result={summary}/>}
    <Panel title="Ponctualité par compagnie">
      <Paged result={airlines} page={page} setPage={setPage} columns={[
        ['carrier', 'Compagnie'], ...trafficColumns.slice(1),
        ['mean_delay', 'Retard moyen', value => fmt(value, ' min')],
        ['median_delay', 'Retard médian', value => fmt(value, ' min')], ['diverted', 'Déroutements'],
      ]}/>
    </Panel>
  </>;
}

function ModelCurve({ models, x, y, xLabel, yLabel }) {
  const palette = ['#8495ad', '#669bff', '#e09431', '#38baa2'];
  return <div className="chart"><ResponsiveContainer width="100%" height="100%">
    <LineChart margin={{left:15,right:14,top:8,bottom:12}}>
      <CartesianGrid stroke="#233249"/>
      <XAxis type="number" dataKey={x} domain={[0,1]} tick={axis} label={{value:xLabel,position:'insideBottom',offset:-8}}/>
      <YAxis type="number" domain={[0,1]} tick={axis} label={{value:yLabel,angle:-90,position:'insideLeft'}}/>
      <Tooltip contentStyle={tooltip}/>
      <Legend verticalAlign="top"/>
      {Object.entries(models).map(([name, entry], index) =>
        <Line key={name} data={entry.curve} name={name} dataKey={y} stroke={palette[index % palette.length]}
          dot={false} strokeWidth={2} isAnimationActive={false}/>)}
    </LineChart>
  </ResponsiveContainer></div>;
}

function Prediction() {
  const result = useApi('model');
  const [prediction, setPrediction] = useState({});
  if (!result.data) return <Status result={result}/>;
  const model = result.data;
  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    const [hour, minute] = fields.scheduled_dep.split(':').map(Number);
    setPrediction({ busy: true });
    try {
      setPrediction({ data: await api('predictions/delay', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...fields, scheduled_dep: hour * 100 + minute, distance: Number(fields.distance) }),
      }) });
    } catch (error) {
      setPrediction({ error: error.message });
    }
  }
  return <>
    <Panel title="Caractéristiques prévues" caption={'Modèle expérimental · ' + model.source + ' · ' + model.algorithm}>
      <form onSubmit={submit} className="prediction-form">
        <label>Date du vol<input type="date" name="flight_date" defaultValue={model.test_from} required/></label>
        {Object.entries({ carrier: 'Compagnie', origin: 'Départ', destination: 'Arrivée' }).map(([key, label]) =>
          <label key={key}>{label}<select name={key} defaultValue="" required><option value="" disabled>Sélectionner</option>
            {model.levels[key].map(code => <option key={code}>{code}</option>)}
          </select></label>)}
        <label>Heure locale prévue<input name="scheduled_dep" type="time" defaultValue="12:00" required/></label>
        <label>Distance (miles)<input name="distance" type="number" min={model.distance_min} max={model.distance_max} step="any" required/></label>
        <button className="primary" disabled={prediction.busy}>{prediction.busy ? 'Calcul…' : 'Estimer le risque'}</button>
      </form>
      <div aria-live="polite">
        {prediction.error && <p className="notice">{prediction.error}</p>}
        {prediction.data && <div className="prediction-result">
          <strong>{fmt(prediction.data.probability * 100, ' %')}</strong>
          <p>{prediction.data.predicted_class ? 'Retard estimé ≥ 15 minutes' : 'Retard estimé inférieur à 15 minutes'}</p>
          <small>{prediction.data.warning} Seuil {fmt(prediction.data.threshold * 100, ' %')} · Version {prediction.data.model_version}</small>
        </div>}
      </div>
    </Panel>
    <Panel title="Évaluation sur périodes séparées"
      caption={fmt(model.train_rows) + ' vols d’apprentissage · ' + fmt(model.test_rows) + ' vols de test à partir du ' + dateLabel(model.test_from)}>
      <Table rows={Object.entries(model.metrics).map(([name, row]) => ({ name, ...row }))} columns={[
        ['name', 'Modèle'], ['precision', 'Précision', value => fmt(value * 100, ' %')], ['recall', 'Rappel', value => fmt(value * 100, ' %')],
        ['f1', 'F1', value => fmt(value)], ['auc', 'AUC ROC', value => fmt(value)],
        ...(model.format === 2 ? [['pr_auc', 'Aire PR', value => fmt(value)], ['brier', 'Brier', value => fmt(value)]] : []),
        ['confusion', 'Matrice TN / FP / FN / TP', values => ['tn', 'fp', 'fn', 'tp'].map(key => fmt(values[key])).join(' / ')],
      ]}/>
    </Panel>
    {model.format === 2 && <div className="split">
      <Panel title="Courbe ROC"><ModelCurve models={model.metrics} x="fpr" y="recall" xLabel="Faux positifs" yLabel="Rappel"/></Panel>
      <Panel title="Courbe précision-rappel"><ModelCurve models={model.metrics} x="recall" y="precision" xLabel="Rappel" yLabel="Précision"/></Panel>
    </div>}
  </>;
}

function Live() {
  const [page, setPage] = useState(1);
  const [zone, setZone] = useState('');
  const [period, setPeriod] = useState('now');
  const [search, setSearch] = useState('');
  const [country, setCountry] = useState('');
  const [minimumAltitude, setMinimumAltitude] = useState('');
  const [maximumAltitude, setMaximumAltitude] = useState('');
  const [minimumSpeed, setMinimumSpeed] = useState('');
  const [maximumSpeed, setMaximumSpeed] = useState('');
  const [airState, setAirState] = useState('all');
  const [selected, setSelected] = useState(null);
  const result = useApi(withQuery('stream/analytics', { zone, period }), 10000);
  const windows = useApi(withQuery('stream/status', { zone }, { page }), 10000);
  const catalog = useApi('stream/status?limit=1', 10000);
  const data = result.data;
  const snapshot = data?.snapshot;
  const filteredPoints = useMemo(() => (data?.positions || []).filter(point => {
    const term = search.trim().toLowerCase();
    return (!term || point.icao24?.toLowerCase().includes(term) || point.callsign?.toLowerCase().includes(term))
      && (!country || point.origin_country === country)
      && (minimumAltitude === '' || (point.altitude != null && point.altitude >= Number(minimumAltitude)))
      && (maximumAltitude === '' || (point.altitude != null && point.altitude <= Number(maximumAltitude)))
      && (minimumSpeed === '' || (point.velocity != null && point.velocity >= Number(minimumSpeed)))
      && (maximumSpeed === '' || (point.velocity != null && point.velocity <= Number(maximumSpeed)))
      && (airState === 'all' || (airState === 'air' && point.on_ground === false) || (airState === 'ground' && point.on_ground === true));
  }), [data?.positions, search, country, minimumAltitude, maximumAltitude, minimumSpeed, maximumSpeed, airState]);
  const trajectories = useMemo(() => Object.values(filteredPoints.reduce((tracks, point) => {
    const key = point.icao24 || 'unknown';
    (tracks[key] ||= []).push(point);
    return tracks;
  }, {})).filter(track => track.length > 1), [filteredPoints]);
  const countries = [...new Set((data?.positions || []).map(point => point.origin_country).filter(Boolean))].sort();
  const selectPoint = useCallback(point => setSelected(point), []);
  const liveLabel = {active:'Flux temps réel', stale:'Dernière valeur connue · état périmé',
    reconnecting:'Reconnexion en cours', quota:'Quota OpenSky atteint', disconnected:'Collecteur déconnecté',
    no_data:'En attente de la première capture'}[data?.status || 'no_data'];
  return <>
    <div className="live-toolbar">
      <label>Zone observée<select value={zone} onChange={event => { setZone(event.target.value); setPage(1); }}>
        <option value="">Toutes les zones</option>
        {catalog.data?.zones.map(item => <option key={item}>{item}</option>)}
      </select></label>
      <label>Période observée<select aria-label="Période des observations" value={period} onChange={event => setPeriod(event.target.value)}>
        {(data?.available_periods || [{value:'now',label:'Maintenant',available:true}]).map(item =>
          <option key={item.value} value={item.value} disabled={!item.available}>{item.label}{item.available ? '' : ' · indisponible'}</option>)}
      </select></label>
      <div><b>État</b><span className={'live-state ' + (data?.status || 'no_data')} role="status">{liveLabel}</span></div>
      <div><b>Collecteur</b><span>{data?.service?.collector || catalog.data?.service?.collector || 'inactif'}</span></div>
      <div><b>Streaming Spark</b><span>{data?.service?.stream || catalog.data?.service?.stream || 'hors ligne'}</span></div>
    </div>
    {result.error && <p className="notice" role="status">Mise à jour impossible : {result.error} Les dernières données affichées sont conservées.</p>}
    {data?.service?.error && <p className="notice" role="status">{data.service.error}</p>}
    {data && <p className="freshness">Dernière capture : {stamp(data.metrics.latest_observed_at)} · Période réellement couverte : {stamp(data.selected_coverage.from)} – {stamp(data.selected_coverage.to)}{data.status === 'stale' ? ' · données conservées et signalées comme périmées' : ''}</p>}
    {!data ? <Status result={result}/> : data.status === 'no_data' ? <p className="empty" role="status">Aucune capture OpenSky reçue. Les valeurs restent vides jusqu’à la disponibilité de données réelles.</p> : <>
    <div className="metrics live-metrics">
      <Metric label="Aéronefs observés maintenant" value={fmt(data.metrics.current_aircraft)} detail="Instantané ADS-B OpenSky" icon={Plane}/>
      <Metric label="En vol" value={fmt(data.metrics.airborne)} detail="Positions signalées en vol" icon={Activity} color="mint"/>
      <Metric label="Au sol" value={fmt(data.metrics.ground)} detail="Positions signalées au sol" icon={Globe2} color="amber"/>
      <Metric label="Aéronefs distincts" value={data.metrics.distinct_aircraft == null ? '—' : fmt(data.metrics.distinct_aircraft)}
        detail={data.metrics.distinct_complete ? 'Période sélectionnée' : 'Couverture incomplète pour un décompte exact'} icon={Radio}/>
      <Metric label="Observations valides" value={fmt(data.metrics.observations)} detail={period === 'now' ? 'Positions de l’instantané courant' : 'Positions persistées par Spark'} icon={Database}/>
      <Metric label="Altitude moyenne" value={fmt(data.metrics.mean_altitude, ' m')} detail="Instantané courant · altitude géométrique si reçue" icon={Gauge}/>
      <Metric label="Vitesse moyenne" value={fmt(data.metrics.mean_speed, ' m/s')} detail="Instantané courant" icon={Activity}/>
      <Metric label="Événements observés" value={fmt(data.metrics.events)} detail={'Rejets invalides : ' + fmt(data.metrics.invalid)} icon={TriangleAlert} color="pink"/>
    </div>
    <div className="live-filters" aria-label="Filtres des positions OpenSky">
      <label>ICAO24 ou indicatif<input aria-label="Rechercher ICAO24 ou indicatif" value={search} onChange={event => setSearch(event.target.value)} placeholder="ex. 4b1804 ou callsign"/></label>
      <label>Pays OpenSky<select aria-label="Pays OpenSky" value={country} onChange={event => setCountry(event.target.value)}>
        <option value="">Tous les pays reçus</option>{countries.map(item => <option key={item}>{item}</option>)}
      </select></label>
      <label>État<select aria-label="État de vol" value={airState} onChange={event => setAirState(event.target.value)}>
        <option value="all">Tous</option><option value="air">En vol</option><option value="ground">Au sol</option>
      </select></label>
      <label>Altitude min. (m)<input type="number" min="0" value={minimumAltitude} onChange={event => setMinimumAltitude(event.target.value)}/></label>
      <label>Altitude max. (m)<input type="number" min="0" value={maximumAltitude} onChange={event => setMaximumAltitude(event.target.value)}/></label>
      <label>Vitesse min. (m/s)<input type="number" min="0" value={minimumSpeed} onChange={event => setMinimumSpeed(event.target.value)}/></label>
      <label>Vitesse max. (m/s)<input type="number" min="0" value={maximumSpeed} onChange={event => setMaximumSpeed(event.target.value)}/></label>
      <button type="button" className="live-filter-reset" onClick={() => {
        setPage(1); setZone(''); setPeriod('now'); setSearch(''); setCountry('');
        setMinimumAltitude(''); setMaximumAltitude(''); setMinimumSpeed(''); setMaximumSpeed('');
        setAirState('all'); setSelected(null);
      }}>Réinitialiser</button>
    </div>
    <div className="split">
    <Panel title="Carte des positions OpenSky" caption={(snapshot?.source || 'OpenSky direct') + ' · ' + stamp(snapshot?.observed_at) + ' · Zone ' + (snapshot?.zone || zone || '—') + ' · ' + filteredPoints.length + ' position(s) filtrée(s)'}>
      {filteredPoints.length ? <MapView points={filteredPoints} trajectories={trajectories} onPoint={selectPoint}/> :
        <p className="empty">Aucune position ne correspond aux filtres pour cette période.</p>}
    </Panel>
    <Panel title="Détails de l’aéronef" caption={selected ? (selected.callsign?.trim() || selected.icao24) : 'Sélectionnez un marqueur sur la carte'}>
      {selected ? <dl className="source-list"><dt>ICAO24</dt><dd>{selected.icao24 || '—'}</dd>
        <dt>Indicatif déclaré</dt><dd>{selected.callsign?.trim() || '—'}</dd><dt>Pays OpenSky</dt><dd>{selected.origin_country || 'Non communiqué'}</dd>
        <dt>État</dt><dd>{selected.on_ground == null ? 'Non communiqué' : selected.on_ground ? 'Au sol' : 'En vol'}</dd>
        <dt>Altitude</dt><dd>{fmt(selected.altitude, ' m')}</dd><dt>Vitesse</dt><dd>{fmt(selected.velocity, ' m/s')}</dd>
        <dt>Cap</dt><dd>{fmt(selected.heading, '°')}</dd><dt>Observation</dt><dd>{stamp(selected.event_time)}</dd>
        <dt>Position</dt><dd>{fmt(selected.latitude)}, {fmt(selected.longitude)}</dd></dl> :
        <p className="empty">Aucune route, destination ou arrivée n’est déduite de ces positions.</p>}
    </Panel></div>
    <div className="split">
    <Panel title="Évolution des observations" caption="Fenêtres Spark de cinq minutes · observations ADS-B réelles">
      {data.timeline.length ? <div className="chart"><ResponsiveContainer width="100%" height="100%"><LineChart data={data.timeline}>
        <CartesianGrid stroke="#233249" vertical={false}/><XAxis dataKey="start" tick={axis} tickFormatter={value => new Date(value).toLocaleTimeString('fr-FR',{timeZone:'UTC',hour:'2-digit',minute:'2-digit'})}/>
        <YAxis tick={axis}/><Tooltip contentStyle={tooltip} labelFormatter={value => stamp(value)}/>
        <Line type="monotone" dataKey="events" name="Observations" stroke="#669bff" strokeWidth={2} dot={false} isAnimationActive={false}/>
        <Line type="monotone" dataKey="invalid" name="Invalides" stroke="#ffad67" strokeWidth={1.5} dot={false} isAnimationActive={false}/>
      </LineChart></ResponsiveContainer></div> : <p className="empty">Aucune fenêtre Spark sur cette période.</p>}
    </Panel>
    <Panel title="Pays déclarés par OpenSky" caption="Répartition des positions de l’instantané courant">
      <Table rows={data.country_distribution} columns={[[ 'country','Pays déclaré' ],[ 'aircraft','Aéronefs' ]]}/>
    </Panel></div>
    </>}
    <Panel title="Fenêtres Spark du flux" caption="Les sources OpenSky direct, archives et simulation restent identifiées séparément.">
      <Paged result={windows} page={page} setPage={setPage} columns={[
        ['source', 'Source'], ['zone', 'Zone'], ['start', 'Début', stamp], ['aircraft', 'Aéronefs distincts'],
        ['events', 'Événements'], ['invalid', 'Invalides', (value, row) => fmt(value) + ' · ' + fmt(value / row.events * 100, ' %')],
        ['latest', 'Dernier événement', stamp],
      ]}/>
    </Panel>
  </>;
}

function AirportNetwork({ filter, onFilter }) {
  const [page, setPage] = useState(1);
  const routes = useApi(withQuery('routes', filter, { limit: 30 }));
  const hubs = useApi('network?page=' + page);
  const [search, setSearch] = useState('');
  const airports = useApi(search.trim().length >= 2 ? withQuery('airports', { search }, { limit: 8 }) : null);
  const select = React.useCallback(code => onFilter(previous => ({ ...previous, airport: code })), [onFilter]);
  return <>
    <Panel title="Carte des liaisons" caption="30 liaisons principales selon les filtres">
      <label className="airport-search">Rechercher un aéroport<input value={search} onChange={event => setSearch(event.target.value)}
        placeholder="Nom, ville, IATA ou ICAO"/></label>
      {search.trim().length >= 2 && (airports.data ? <div className="airport-results">
        {airports.data.items.length ? airports.data.items.map(item => <button key={item.code} type="button"
          onClick={() => select(item.code)}>{item.code} · {item.name}</button>) : <p>Aucun aéroport trouvé.</p>}
      </div> : <Status result={airports}/>)}
      {routes.data ? (routes.data.items.some(route => route.origin_lat != null && route.destination_lat != null)
        ? <MapView routes={routes.data.items} onAirport={select}/>
        : <p className="empty">Aucune liaison géolocalisée pour ces filtres.</p>) : <Status result={routes}/>}
    </Panel>
    <div className="split">
      <Panel title="Aéroports les plus connectés" caption={`Degrés et volumes calculés par ${hubs.data?.graph_engine || 'Apache Spark GraphX'} sur le snapshot importé`}>
        <Paged result={hubs} page={page} setPage={setPage} columns={[
          ['code', 'Code'], ['incoming', 'Entrant'], ['outgoing', 'Sortant'], ['degree', 'Total'],
          ['inbound_flights', 'Vols entrants', value => fmt(value)],
          ['outbound_flights', 'Vols sortants', value => fmt(value)],
        ]}/>
      </Panel>
      <Panel title="Liaisons les plus fréquentes">
        {routes.data ? <Table rows={routes.data.items} columns={[
          ['origin', 'Départ'], ['destination', 'Arrivée'], ['weight', 'Vols', value => fmt(value)],
        ]}/> : <Status result={routes}/>}
      </Panel>
    </div>
  </>;
}

function Quality() {
  const result = useApi('quality');
  if (!result.data) return <Status result={result}/>;
  const data = result.data;
  const fields = {
    arr_delay: 'Retard à l’arrivée', dep_delay: 'Retard au départ', distance: 'Distance', cancelled: 'Annulation',
    diverted: 'Déroutement', scheduled_dep: 'Heure prévue', origin_name: 'Aéroport de départ', destination_name: 'Aéroport d’arrivée',
  };
  return <>
    <div className="metrics">
      <Metric label="Lignes lues" value={fmt(data.raw)} detail={data.source} icon={Database}/>
      <Metric label="Lignes retenues" value={fmt(data.accepted)} detail="Après validation et dédoublonnage" icon={Activity} color="mint"/>
      <Metric label="Lignes rejetées" value={fmt(data.rejected)} detail="Date ou code invalide" icon={TriangleAlert} color="amber"/>
      <Metric label="Doublons" value={fmt(data.duplicates)} detail="Lignes normalisées identiques" icon={Database} color="pink"/>
    </div>
    <div className="split">
      <Panel title="Champs manquants"><Table rows={Object.entries(data.missing).map(([key, count]) => ({ key, count }))}
        columns={[[ 'key', 'Champ', value => fields[value] || value ], [ 'count', 'Lignes', value => fmt(value) ]]}/></Panel>
      <Panel title="Sources et couverture">
        <dl className="source-list"><dt>Trafic historique</dt><dd>{data.source} · {dateLabel(data.from)} au {dateLabel(data.to)}</dd>
          <dt>Calcul Spark</dt><dd>{stamp(data.computed_at)} · Schéma {data.schema_version}</dd>
          <dt>Fichiers de vols</dt><dd>{data.files.join(', ')}</dd>
          <dt>Référentiel</dt><dd>OurAirports · Jointure sur le code IATA</dd>
          <dt>Couverture</dt><dd>BTS couvre les transporteurs déclarants américains. OpenSky dépend de la réception ADS-B.</dd>
        </dl>
      </Panel>
    </div>
  </>;
}

function Filters({ value, onChange, range }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  const update = (key, value) => setDraft(previous => ({ ...previous, [key]: value }));
  const outsideCoverage = Boolean(range?.from && range?.to && (
    (value.from && (value.from < range.from || value.from > range.to)) ||
    (value.to && (value.to < range.from || value.to > range.to))
  ));
  return <form className="filters" onSubmit={event => { event.preventDefault(); onChange(draft); }}>
    <label>Du<input type="date" max={draft.to || undefined} value={draft.from || ''}
      onChange={event => update('from', event.target.value)}/></label>
    <label>Au<input type="date" min={draft.from || undefined} value={draft.to || ''}
      onChange={event => update('to', event.target.value)}/></label>
    <label>Aéroport<input placeholder="Tous" maxLength={3} pattern="[A-Z0-9]{3}" value={draft.airport || ''}
      onChange={event => update('airport', event.target.value.toUpperCase())}/></label>
    <label>Compagnie<input placeholder="Toutes" maxLength={8} pattern="[A-Z0-9]{2,8}" value={draft.airline || ''}
      onChange={event => update('airline', event.target.value.toUpperCase())}/></label>
    <label>Pays de départ<input placeholder="Tous" maxLength={2} pattern="[A-Z]{2}" value={draft.country || ''}
      onChange={event => update('country', event.target.value.toUpperCase())}/></label>
    <button className="primary">Appliquer</button>
    {Object.values(draft).some(Boolean) && <button type="button" onClick={() => { setDraft({}); onChange({}); }}>Effacer</button>}
    {range?.from && range?.to && <p className={'filter-note' + (outsideCoverage ? ' warning' : '')}
      role={outsideCoverage ? 'alert' : undefined}>
      {outsideCoverage
        ? `La période disponible va du ${dateLabel(range.from)} au ${dateLabel(range.to)}. Les dates hors plage ne renverront aucun vol.`
        : `Période disponible : du ${dateLabel(range.from)} au ${dateLabel(range.to)}.`}
    </p>}
  </form>;
}

function currentPage() {
  const hash = window.location.hash.slice(1);
  return pages.some(([key]) => key === hash) ? hash : 'overview';
}

function App() {
  const [active, setActive] = useState(currentPage);
  const [theme, setTheme] = useState(() => localStorage.getItem('flight-theme') || 'dark');
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem('flight-theme', theme);
  }, [theme]);
  const [filter, setFilter] = useState({});
  const quality = useApi('quality');
  useEffect(() => {
    function update() { setActive(currentPage()); }
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);
  useEffect(() => {
    document.querySelector('nav a[aria-current="page"]')?.scrollIntoView({block:'nearest',inline:'nearest',behavior:'smooth'});
  }, [active]);
  const [, title, , caption] = pages.find(([id]) => id === active);
  const components = { overview: Overview, traffic: Traffic, delays: Delays, prediction: Prediction,
    live: Live, network: AirportNetwork, quality: Quality };
  const Page = components[active];
  const showFilters = ['overview', 'traffic', 'delays', 'network'].includes(active);
  return <div className="shell">
    <aside className="sidebar">
      <a href="#overview" className="brand"><i><Plane size={22}/></i><span>Flight<strong>Analytics</strong></span></a>
      <nav aria-label="Navigation principale">{pages.map(([key, label, Icon]) =>
        <a key={key} href={'#' + key} aria-current={active === key ? 'page' : undefined}><Icon size={19}/>{label}</a>)}
      </nav>
      <div className="sidebar-foot"><Database size={16}/><span>Apache Spark · FastAPI</span></div>
    </aside>
    <main>
      <header className="top"><span><Activity size={16}/>Analyse du trafic aérien</span>
        <div className="top-tools"><div className="analysis-mode" role="group" aria-label="Mode d’analyse">
          <a href="#overview" aria-current={active !== 'live' ? 'page' : undefined}>Historique</a>
          <a href="#live" aria-current={active === 'live' ? 'page' : undefined}>Temps réel</a>
        </div><button type="button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          aria-label={theme === 'dark' ? 'Activer le thème clair' : 'Activer le thème sombre'}>{theme === 'dark' ? 'Thème clair' : 'Thème sombre'}</button>
          <a href="/docs" target="_blank" rel="noreferrer">Documentation API</a></div></header>
      <div className="content">
        <div className="page-head"><div>
          <div className="source"><span/>{active === 'live' ? 'OpenSky · ADS-B' : (quality.data?.source || 'Historique') + ' · OurAirports'}</div>
          <h1>{title}</h1><p>{caption}</p>
        </div>{showFilters && <a className="button export" href={'/api/v1/' + withQuery('export', filter)}>
          <ArrowDownToLine size={17}/> Exporter CSV</a>}</div>
        {showFilters && <Filters value={filter} onChange={setFilter} range={quality.data}/>}
        <Page key={active + (active === 'network' ? '' : JSON.stringify(filter))} filter={filter} onFilter={setFilter}/>
      </div>
    </main>
  </div>;
}

createRoot(document.getElementById('root')).render(<App/>);
