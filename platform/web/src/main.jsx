import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

const strings = {
  en: {
    title: 'HEMS Experiment Lab', fixture: 'Isolated CityLearn EV fixture', options: 'Run configuration',
    token: 'Runtime access token', topology: 'Topology', condition: 'Test condition', budget: 'Model call budget',
    submit: 'Queue experiment', job: 'Run status', cancel: 'Cancel run', export: 'Export run JSON',
    output: 'Observed outcome', trace: 'Workflow trace', detail: 'Inspect full result', noResult: 'Queue an experiment to see its result.',
    prediction: 'Optimizer prediction', observed: 'CityLearn observation', hour: 'Simulation hour',
    errors: 'Request failed', hint: 'Runs use isolated CityLearn copies. The scripted provider runs offline.',
    graph: 'Causal graph metadata', loadGraph: 'Load causal graph', node: 'Variable', observations: 'Public observations',
    runId: 'Saved run ID', loadRun: 'Load saved run',
    preference: 'Optional EV request', preview: 'Interpret request', editGain: 'EV gain (kWh)',
    confirm: 'Confirm this gain at simulation hour 18', relax: 'Permit a lower target than the default',
    clarify: 'Specify one gain from 0.1 to 1 kWh, for example: add 0.5 kWh.',
    opening: 'Opening', settled: 'Settled', unavailable: 'Unavailable', measure: 'Measurement',
    pause: 'Pause for approval before simulation', approve: 'Approve isolated simulation',
    house: 'House and Twin', citylearn: 'CityLearn measurements', twin: 'Twin predictions and residuals',
    comparison: 'EV fixture comparisons', loadComparison: 'Compare selected condition',
    cohort: 'Default 0.5 kWh target and five-call budget', noCohort: 'No matching runs.',
    counts: ['Submitted', 'Completed', 'Verified', 'Fallback', 'Failed', 'Cancelled', 'Pending'],
    variant: 'Workflow variant', validation: 'Validation and dispatch',
    timeline: 'Measurement timeline',
    estimates: 'Energy estimates from measured charge and nominal capacity',
    provider: 'Decision provider', scripted: 'Scripted', live: 'GapGPT Qwen (live calls)',
    connection: 'Check GapGPT connection (one live call)', connectionState: 'Connection check',
    flow: 'Execution order', route: 'Route', diagnose: 'Diagnose when requested', choose: 'Choose intervention',
    verify: 'Verify outcome',
  },
  fa: {
    title: 'آزمایشگاه مدیریت انرژی خانه', fixture: 'آزمایش ایزولهٔ خودروی برقی در CityLearn', options: 'پیکربندی اجرا',
    token: 'توکن دسترسی', topology: 'معماری', condition: 'شرط آزمون', budget: 'سقف فراخوانی مدل',
    submit: 'افزودن آزمایش به صف', job: 'وضعیت اجرا', cancel: 'لغو اجرا', export: 'دریافت فایل JSON',
    output: 'نتیجهٔ مشاهده‌شده', trace: 'ردیابی گردش کار', detail: 'مشاهدهٔ نتیجهٔ کامل', noResult: 'برای دیدن نتیجه، یک آزمایش به صف اضافه کنید.',
    prediction: 'پیش‌بینی بهینه‌ساز', observed: 'مشاهدهٔ CityLearn', hour: 'ساعت شبیه‌سازی',
    errors: 'درخواست ناموفق بود', hint: 'اجراها در نسخه‌های ایزولهٔ CityLearn انجام می‌شوند. ارائه‌دهندهٔ اسکریپتی آفلاین است.',
    graph: 'فرادادهٔ گراف علّی', loadGraph: 'بارگذاری گراف علّی', node: 'متغیر', observations: 'مشاهدات عمومی',
    runId: 'شناسهٔ اجرای ذخیره‌شده', loadRun: 'بارگذاری اجرای ذخیره‌شده',
    preference: 'درخواست اختیاری خودرو', preview: 'تفسیر درخواست', editGain: 'افزایش شارژ خودرو (کیلووات‌ساعت)',
    confirm: 'تأیید افزایش شارژ در ساعت ۱۸ شبیه‌سازی', relax: 'اجازه برای هدف کمتر از مقدار پیش‌فرض',
    clarify: 'یک مقدار بین ۰٫۱ و ۱ کیلووات‌ساعت وارد کنید، برای مثال: افزایش شارژ خودرو ۰٫۵ کیلووات‌ساعت.',
    opening: 'شروع', settled: 'پس از اجرا', unavailable: 'ناموجود', measure: 'اندازه‌گیری',
    pause: 'توقف برای تأیید پیش از شبیه‌سازی', approve: 'تأیید شبیه‌سازی ایزوله',
    house: 'خانه و مدل دوقلو', citylearn: 'اندازه‌گیری‌های CityLearn', twin: 'پیش‌بینی‌ها و باقیمانده‌های مدل دوقلو',
    comparison: 'مقایسهٔ آزمایش‌های خودرو', loadComparison: 'مقایسهٔ شرط انتخاب‌شده',
    cohort: 'هدف پیش‌فرض ۰٫۵ کیلووات‌ساعت و سقف پنج فراخوانی', noCohort: 'اجرای مطابق وجود ندارد.',
    counts: ['ثبت‌شده', 'تکمیل‌شده', 'تأییدشده', 'بازگشت ایمن', 'ناموفق', 'لغوشده', 'در انتظار'],
    variant: 'گونهٔ گردش کار', validation: 'اعتبارسنجی و ارسال فرمان',
    timeline: 'روند زمانی اندازه‌گیری‌ها',
    estimates: 'برآورد انرژی از شارژ اندازه‌گیری‌شده و ظرفیت اسمی',
    provider: 'ارائه‌دهندهٔ تصمیم', scripted: 'اسکریپتی', live: 'GapGPT Qwen (فراخوانی زنده)',
    connection: 'بررسی اتصال GapGPT (یک فراخوانی زنده)', connectionState: 'وضعیت اتصال',
    flow: 'ترتیب اجرا', route: 'انتخاب مسیر', diagnose: 'تشخیص در صورت نیاز', choose: 'انتخاب مداخله',
    verify: 'تأیید نتیجه',
  },
};
const topologies = ['centralized', 'hierarchical', 'decentralized'];
const conditions = ['none', 'timeout', 'malformed', 'disagree', 'revoked', 'missing', 'no_delivery',
  'lost_acknowledgement', 'stale_evidence', 'invalid_schedule', 'diagnostic_abstention'];
const persian = {
  centralized: 'متمرکز', hierarchical: 'سلسله‌مراتبی', decentralized: 'غیرمتمرکز', none: 'عادی',
  timeout: 'پایان مهلت', malformed: 'پاسخ نامعتبر', disagree: 'اختلاف', revoked: 'لغو مجوز',
  missing: 'ارائه‌دهنده در دسترس نیست', no_delivery: 'تحویل نامعلوم', diagnostic_abstention: 'خودداری از تشخیص',
  lost_acknowledgement: 'تأیید دریافت گم شده', stale_evidence: 'شواهد قدیمی', invalid_schedule: 'برنامهٔ نامعتبر',
  queued: 'در صف', running: 'در حال اجرا', completed: 'تکمیل شد', failed: 'ناموفق',
  cancelled: 'لغو شد', verified: 'تأیید شد', fallback: 'بازگشت ایمن',
  awaiting_approval: 'در انتظار تأیید',
  core: 'اصلی', single_action: 'تک‌اقدامی',
};

function App() {
  const [lang, setLang] = useState('en');
  const [token, setToken] = useState('');
  const [topology, setTopology] = useState('hierarchical');
  const [condition, setCondition] = useState('none');
  const [variant, setVariant] = useState('core');
  const [provider, setProvider] = useState('scripted');
  const [connectionState, setConnectionState] = useState(null);
  const [checking, setChecking] = useState(false);
  const [budget, setBudget] = useState(5);
  const [run, setRun] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const pendingSubmission = useRef(null);
  const [graph, setGraph] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [signal, setSignal] = useState('outdoor_dry_bulb_temperature');
  const [node, setNode] = useState('');
  const [savedId, setSavedId] = useState('');
  const [preferenceText, setPreferenceText] = useState('');
  const [draft, setDraft] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [relaxed, setRelaxed] = useState(false);
  const [requireApproval, setRequireApproval] = useState(false);
  const previewSequence = useRef(0);
  const t = strings[lang];
  const label = id => lang === 'fa' ? persian[id] ?? id : id?.replaceAll('_', ' ');
  const number = new Intl.NumberFormat(lang, {maximumFractionDigits: 3});

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr';
    document.title = t.title;
  }, [lang, t.title]);

  async function request(path, options = {}) {
    const response = await fetch(path, {...options, headers: {
      'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json', ...options.headers,
    }});
    if (!response.ok) throw new Error(String(response.status));
    return await response.json();
  }

  useEffect(() => {
    if (!run || !['queued', 'running'].includes(run.state) || !token) return;
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        setRun(await request('/runs/' + run.id, {signal: controller.signal}));
        setError(null);
      } catch (error) {
        if (error.name !== 'AbortError') {
          setError(error.message);
          timer = setTimeout(poll, 3000);
        }
      }
    }
    timer = setTimeout(poll, 1500);
    return () => {clearTimeout(timer); controller.abort();};
  }, [run, token]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const preference = draft?.status === 'draft' ?
      {ev_gain_kwh: draft.ev_gain_kwh, confirmed, relaxation_confirmed: relaxed} : null;
    const body = JSON.stringify({topology, condition, variant, provider, call_budget: budget, preference,
      require_approval: requireApproval});
    if (pendingSubmission.current?.body !== body) pendingSubmission.current = {body, key: crypto.randomUUID()};
    try {
      setRun(await request('/runs', {method: 'POST', headers: {'Idempotency-Key': pendingSubmission.current.key}, body}));
      pendingSubmission.current = null;
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  }

  function download() {
    const link = document.createElement('a');
    const url = URL.createObjectURL(new Blob([JSON.stringify(run, null, 2)], {type: 'application/json'}));
    link.href = url;
    link.download = `hems-${run.id}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  const result = run?.result;
  const aligned = result?.aligned_outcomes;
  const selectedNode = graph?.nodes.find(item => item.id === node);
  const visibleSignals = [
    ['indoor_dry_bulb_temperature', 'Indoor temperature (°C)', 'دمای داخل (°C)'],
    ['outdoor_dry_bulb_temperature', 'Outdoor temperature (°C)', 'دمای خارج (°C)'],
    ['net_electricity_consumption', 'Net grid energy (kWh)', 'انرژی خالص شبکه (kWh)'],
    ['non_shiftable_load', 'Fixed load (kWh)', 'بار ثابت (kWh)'],
    ['solar_generation', 'PV output (kWh)', 'تولید خورشیدی (kWh)'],
    ['electrical_storage_soc', 'Battery charge fraction', 'سهم شارژ باتری'],
    ['connected_electric_vehicle_at_charger_audit_charger_soc', 'EV charge fraction', 'سهم شارژ خودرو'],
  ];
  const reading = value => Number.isFinite(value) ? number.format(value) : t.unavailable;
  const countFields = ['submitted', 'completed', 'verified', 'fallback', 'failed', 'cancelled', 'pending'];
  const timeline = result?.observations ?? [];
  const samples = timeline.map(row => row.readings[signal]).filter(Number.isFinite);
  const low = Math.min(...samples), high = Math.max(...samples);
  const chartHeight = 92;
  const points = timeline.map((row, index) => {
    const value = row.readings[signal];
    return Number.isFinite(value) ?
      [8 + index * 304 / Math.max(1, timeline.length - 1), 8 + (high === low ? .5 : (high - value) / (high - low)) * 76] :
      null;
  });
  return <main>
    <header><div><p className="eyebrow">{t.fixture}</p><h1>{t.title}</h1></div>
      <button onClick={() => setLang(lang === 'en' ? 'fa' : 'en')} lang={lang === 'en' ? 'fa' : 'en'}>
        {lang === 'en' ? 'فارسی' : 'English'}
      </button>
    </header>
    <p className="muted">{t.hint}</p>
    <div className="panels">
      <section aria-labelledby="options">
        <h2 id="options">{t.options}</h2>
        <form onSubmit={submit}>
          <label htmlFor="runtime-token">{t.token}<input id="runtime-token" dir="ltr" type="password" value={token} onChange={e => setToken(e.target.value)} required /></label>
          <label htmlFor="runtime-topology">{t.topology}<select id="runtime-topology" aria-label={t.topology} value={topology} onChange={e => setTopology(e.target.value)}>
            {topologies.map(id => <option key={id} value={id}>{label(id)}</option>)}
          </select></label>
          <label>{t.provider}<select aria-label={t.provider} value={provider} onChange={event => {
            setProvider(event.target.value); if (event.target.value === 'gapgpt') setCondition('none');
          }}>
            <option value="scripted">{t.scripted}</option><option value="gapgpt">{t.live}</option>
          </select></label>
          {provider === 'gapgpt' && <button type="button" disabled={!token || checking} onClick={async () => {
            setChecking(true);
            try {
              setConnectionState((await request('/model-profiles/gapgpt/check', {method: 'POST'})).status);
              setError(null);
            } catch (error) {setError(error.message);}
            finally {setChecking(false);}
          }}>{t.connection}</button>}
          {provider === 'gapgpt' && connectionState && <p role="status">{t.connectionState} · {label(connectionState)}</p>}
          <label htmlFor="runtime-condition">{t.condition}<select id="runtime-condition" aria-label={t.condition}
            value={condition} disabled={provider === 'gapgpt'} onChange={e => setCondition(e.target.value)}>
            {conditions.map(id => <option key={id} value={id}>{label(id)}</option>)}
          </select></label>
          <label>{t.variant}<select aria-label={t.variant} value={variant} onChange={event => setVariant(event.target.value)}>
            {['core', 'single_action'].map(id => <option key={id} value={id}>{label(id)}</option>)}
          </select></label>
          <label>{t.budget}<input type="number" min="0" max="5" value={budget} onChange={e => setBudget(Number(e.target.value))} required /></label>
          <label>{t.preference}<input value={preferenceText} maxLength="500" onChange={event => {
            previewSequence.current += 1;
            setPreferenceText(event.target.value); setDraft(null); setConfirmed(false); setRelaxed(false);
          }} /></label>
          <button type="button" disabled={!token || !preferenceText.trim()} onClick={async () => {
            const sequence = ++previewSequence.current;
            try {
              const preview = await request('/preferences/preview', {method: 'POST', body: JSON.stringify({text: preferenceText})});
              if (sequence !== previewSequence.current) return;
              setDraft(preview);
              setConfirmed(false); setRelaxed(false); setError(null);
            } catch (error) { setError(error.message); }
          }}>{t.preview}</button>
          {draft?.status === 'clarification_required' && <p role="status">{t.clarify}</p>}
          {draft?.status === 'draft' && <>
            <label>{t.editGain}<input type="number" min=".1" max="1" step="any" required value={draft.ev_gain_kwh}
              onChange={event => {setDraft({...draft, ev_gain_kwh: Number(event.target.value)}); setConfirmed(false); setRelaxed(false);}} /></label>
            <label className="check"><input type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />{t.confirm}</label>
            {draft.ev_gain_kwh < .5 && <label className="check"><input type="checkbox" checked={relaxed}
              onChange={event => setRelaxed(event.target.checked)} />{t.relax}</label>}
          </>}
          <label className="check"><input type="checkbox" checked={requireApproval}
            onChange={event => setRequireApproval(event.target.checked)} />{t.pause}</label>
          <button className="primary" disabled={busy || !token || (Boolean(preferenceText.trim()) &&
            (draft?.status !== 'draft' || !confirmed || (draft.ev_gain_kwh < .5 && !relaxed)))}>{t.submit}</button>
        </form>
      </section>
      <section aria-labelledby="job">
        <h2 id="job">{t.job}</h2>
        <form onSubmit={async event => {
          event.preventDefault();
          try {setRun(await request('/runs/' + encodeURIComponent(savedId.trim()))); setError(null);}
          catch (error) {setError(error.message);}
        }}>
          <label>{t.runId}<input dir="ltr" value={savedId} onChange={e => setSavedId(e.target.value)} /></label>
          <button disabled={!token || !savedId.trim()}>{t.loadRun}</button>
        </form>
        {error && <p role="alert">{t.errors} ({error}).</p>}
        <p aria-live="polite">{run ? label(run.state) : t.noResult}</p>
        {run && <div className="buttons">
          <code><bdi>{run.id}</bdi></code>
          {run.state === 'awaiting_approval' && <button type="button" onClick={async () => {
            try {setRun(await request('/runs/' + run.id + '/approve', {method: 'POST'})); setError(null);}
            catch (error) {setError(error.message);}
          }}>{t.approve}</button>}
          {['queued', 'running', 'awaiting_approval'].includes(run.state) && <button type="button" onClick={async () => {
            try {setRun(await request('/runs/' + run.id + '/cancel', {method: 'POST'}));}
            catch (error) {setError(error.message);}
          }}>{t.cancel}</button>}
          <button type="button" onClick={download}>{t.export}</button>
        </div>}
        {result && <><h3 id="observed-outcome">{t.output}</h3><p>{label(result.status) ?? result.error_type}</p>
          {aligned && <dl>
            <div><dt>{t.hour}</dt><dd>{number.format(aligned.settled_step)}</dd></div>
            <div><dt>{t.observed}</dt><dd>{number.format(aligned.observed_ev_energy_kwh)} kWh</dd></div>
            <div><dt>{t.prediction}</dt><dd>{number.format(aligned.optimizer_ev_prediction_kwh)} kWh</dd></div>
          </dl>}
          {result.opening && <details><summary>{t.house}</summary><table>
            <caption>{t.citylearn}</caption>
            <thead><tr><th>{t.measure}</th><th>{t.opening} · {reading(result.opening_step)}</th>
              <th>{t.settled} · {reading(aligned?.settled_step)}</th></tr></thead>
            <tbody>{visibleSignals.map(([id, en, fa]) => <tr key={id}><th scope="row">{lang === 'fa' ? fa : en}</th>
              <td>{reading(result.opening[id])}</td><td>{reading(result.settled?.[id])}</td></tr>)}</tbody>
          </table>
            {timeline.length > 0 && <details><summary>{t.timeline}</summary>
              <label>{t.measure}<select aria-label={t.measure} value={signal} onChange={event => setSignal(event.target.value)}>
                {visibleSignals.map(([id, en, fa]) => <option key={id} value={id}>{lang === 'fa' ? fa : en}</option>)}
              </select></label>
              {samples.length > 0 && <svg viewBox={`0 0 320 ${chartHeight}`} width="320" style={{maxWidth: '100%'}}
                aria-hidden="true" dir="ltr">
                {points.map((point, index) => point && <React.Fragment key={index}>
                  {points[index - 1] && <line x1={points[index - 1][0]} y1={points[index - 1][1]}
                    x2={point[0]} y2={point[1]} stroke="currentColor" />}
                  <circle cx={point[0]} cy={point[1]} r="2" fill="currentColor" />
                </React.Fragment>)}
              </svg>}
              <table><thead><tr><th>{t.hour}</th><th>{t.measure}</th></tr></thead>
                <tbody>{timeline.map(row => <tr key={row.step}><th scope="row">{reading(row.step)}</th>
                  <td>{reading(row.readings[signal])}</td></tr>)}</tbody>
              </table>
            </details>}
            <details><summary>{t.twin}</summary>
              <pre dir="ltr">{JSON.stringify({predictions: result.predictions, residuals: aligned?.twin_residuals}, null, 2)}</pre>
            </details>
            {result.energy_estimates && <details><summary>{t.estimates}</summary>
              <pre dir="ltr">{JSON.stringify(result.energy_estimates, null, 2)}</pre>
            </details>}
          </details>}
          <h3>{t.trace}</h3>
          {result.coordination && <nav aria-label={t.flow}>
            <p>{t.topology} · {label(run.manifest.topology)}</p>
            <ol>
              {[['D1', t.route], ['D2', t.diagnose], ['D5', t.choose]].map(([point, name]) => {
                const index = result.coordination.events.findIndex(event => event.point === point);
                return <li key={point}>{index === -1 ? <span>{point} · {name}</span> :
                  <a href={`#workflow-event-${index}`} onClick={() => {
                    document.getElementById(`workflow-event-${index}`).open = true;
                  }}>{point} · {name}</a>}</li>;
              })}
              {result.solver_status && <li><a href="#validation-dispatch" onClick={() => {
                document.getElementById('validation-dispatch').open = true;
              }}>{t.validation}</a></li>}
              <li><a href="#observed-outcome">{t.verify}</a></li>
            </ol>
          </nav>}
          {result.coordination?.events.map((event, index) => <details id={`workflow-event-${index}`} key={index}>
            <summary><bdi>{event.point}</bdi> · {label(event.status)} · <bdi>{event.role}</bdi></summary>
            <pre dir="ltr">{JSON.stringify(event, null, 2)}</pre>
          </details>)}
          {result.solver_status && <details id="validation-dispatch"><summary>{t.validation}</summary>
            <pre dir="ltr">{JSON.stringify({
              solver: result.solver_status, dispatch: result.validated_dispatch, acknowledgement: result.delivery,
              attempts: result.delivery_attempts, outcome: result.status, reason: result.reason,
            }, null, 2)}</pre>
          </details>}
          <details><summary>{t.detail}</summary><pre dir="ltr">{JSON.stringify(result, null, 2)}</pre></details>
        </>}
      </section>
    </div>
    <section className="graph" aria-labelledby="graph">
      <h2 id="graph">{t.graph}</h2>
      <button disabled={!token} type="button" onClick={async () => {
        try {
          const updated = await request('/causal-graph');
          setGraph(updated);
          setNode(updated.nodes[0]?.id ?? '');
          setError(null);
        } catch (error) {setError(error.message);}
      }}>{t.loadGraph}</button>
      {graph && <><p><bdi>{graph.metadata_version}</bdi></p>
        <label htmlFor="graph-variable">{t.node}<select id="graph-variable" aria-label={t.node} value={node} onChange={e => setNode(e.target.value)}>
          {graph.nodes.map(item => <option key={item.id} value={item.id}>{item.id}</option>)}
        </select></label>
        {selectedNode && <pre dir="ltr">{JSON.stringify(selectedNode, null, 2)}</pre>}
        {graph.edges.filter(item => item.source === node || item.target === node).map(edge =>
          <details key={`${edge.source}:${edge.target}:${edge.lag}`}>
            <summary><bdi>{edge.source} → {edge.target}</bdi></summary>
            <pre dir="ltr">{JSON.stringify(edge, null, 2)}</pre>
          </details>)}
      </>}
    </section>
    <section className="graph" aria-labelledby="comparison">
      <h2 id="comparison">{t.comparison}</h2>
      <p>{t.cohort}</p>
      <button disabled={!token} type="button" onClick={async () => {
        try {setComparison(await request('/comparisons?condition=' + encodeURIComponent(condition))); setError(null);}
        catch (error) {setError(error.message);}
      }}>{t.loadComparison}</button>
      {comparison && <><p>{t.condition} · {label(comparison.condition)}</p>
        {!comparison.cohorts.length && <p>{t.noCohort}</p>}
        {comparison.cohorts.map(row => <details key={row.topology}>
          <summary>{label(row.topology)}</summary>
          <dl>{countFields.map((field, index) => <div key={field}>
            <dt>{t.counts[index]}</dt><dd>{reading(row[field])}</dd>
          </div>)}</dl>
        </details>)}
      </>}
    </section>
  </main>;
}

createRoot(document.getElementById('root')).render(<App />);
