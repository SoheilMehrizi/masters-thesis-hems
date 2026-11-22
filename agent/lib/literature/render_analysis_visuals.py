"""Render curated, source-cited architecture summaries and numerical charts.

Invoked by the main builder. All values live in the reviewed visual-data file;
no NLP number extraction, curve digitization, or external chart runtime is used.
"""
import math
import json


def render_analysis_visuals(root, out, records, pair, esc):
    data = json.loads((root/'research/literature/analyses/visuals.json').read_text(encoding='utf-8'))
    assert set(data) == {r['id'] for r in records}, 'Visual coverage must match the inventory'

    def bi(value):
        return pair(esc(value[0]), esc(value[1]))

    for record in records:
        identity = record['id']
        entry = data[identity]
        folder = 'huang' if identity == 'article-02' else identity

        def sources(pages):
            assert pages and all(isinstance(p, int) and 1 <= p <= record['pages'] for p in pages)
            return '<div class="visual-sources">'+''.join(
                f'<a class="cite" href="assets/{folder}/page-{p:02}.png" target="_blank">PDF · {p}</a>' for p in pages)+'</div>'

        architecture = entry['architecture']
        diagram = '<section id="architecture-map" class="panel analysis-visual"><h2>'+pair('Architecture at a glance', 'معماری در یک نگاه')+'</h2>'
        diagram += '<p class="muted">'+pair('Reviewer redraw of the paper’s method or conceptual framework. Arrows summarize the reading sequence; this is not an implementation or a causal graph.', 'بازطراحی مرورگر از روش یا چارچوب مفهومی مقاله. پیکان‌ها ترتیب خواندن را خلاصه می‌کنند؛ این طرح پیاده‌سازی اجرایی یا گراف علّی نیست.')+'</p>'
        diagram += '<ol class="architecture-flow">'
        for i, node in enumerate(architecture['nodes']):
            diagram += f'<li><button type="button" class="architecture-node" id="architecture-node-{i}" aria-expanded="false" aria-controls="architecture-detail-{i}"><span class="architecture-number">0{i+1}</span><strong>'+bi(node)+'</strong><span class="node-action">'+pair('Explore details +','مشاهده جزئیات +')+'</span></button></li>'
        diagram += '</ol><div class="architecture-detail-list">'
        for i, detail in enumerate(architecture['details']):
            diagram += f'<section class="architecture-detail" id="architecture-detail-{i}" aria-labelledby="architecture-node-{i}"><h3>'+bi(architecture['nodes'][i])+'</h3><p>'+bi(detail)+'</p>'+sources(architecture['pages'])+'</section>'
        diagram += '</div><p>'+bi(architecture['note'])+'</p></section>'
        charts = '<section id="metric-charts" class="panel analysis-visual"><h2>'+pair('Metrics & comparisons', 'نمودار متریک‌ها و مقایسه‌ها')+'</h2><p class="muted">'+pair('Printed source values only; each chart has its own unit and experimental context. Bars start at zero. Missing values and unprinted uncertainty are not estimated. Selected comparisons are shown; full source tables remain below.', 'فقط مقادیر صریح منبع؛ هر نمودار واحد و شرایط آزمایش مستقل دارد. مبنای میله‌ها صفر است. مقدار ناموجود و عدم‌قطعیت چاپ‌نشده تخمین زده نمی‌شود. مقایسه‌های منتخب نمایش داده شده‌اند؛ جدول‌های کامل منبع در ادامه موجودند.')+'</p>'
        if not entry['charts']:
            charts += '<div class="notice">'+bi(entry['unavailable'])+'</div>'
        if len(entry['charts'])>1:
            charts += '<div class="chart-picker" hidden><label for="chart-choice">'+pair('Choose a metric or comparison','انتخاب معیار یا مقایسه')+'</label><select id="chart-choice"><option value="all" data-en="Show all" data-fa="نمایش همه">Show all</option>'
            for n, chart in enumerate(entry['charts']):
                charts += f'<option value="{n}" data-en="{esc(chart["title"][0])}" data-fa="{esc(chart["title"][1])}">{esc(chart["title"][0])}</option>'
            charts += '</select></div>'
        for n, chart in enumerate(entry['charts']):
            values = [row[2] for row in chart['rows']]
            assert values and all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)
            low, high = min(0, min(values)), max(chart.get('axis_max') or 0, max(values))
            if high == low:
                high = low + 1
            span = high-low
            zero = -low/span*100
            charts += f'<figure class="metric-chart" id="metric-chart-{n}"><figcaption><span class="eyebrow">{n+1:02} / {len(entry["charts"]):02}</span><h3>'+bi(chart['title'])+'</h3></figcaption>'
            direction=chart['direction'];reference=chart['reference']
            charts += '<div class="chart-meta"><span class="pill">'+bi([label.split(' · ')[0] for label in chart['unit']])+'</span>'
            if direction:
                charts += '<span class="direction-tag">'+(pair('↓ Lower is better','↓ کمتر بهتر است') if direction=='lower' else pair('↑ Higher is better','↑ بیشتر بهتر است'))+'</span>'
            else:
                charts += '<span class="direction-tag">'+pair('Descriptive values · no ranking','مقادیر توصیفی · بدون رتبه‌بندی')+'</span>'
            charts += '</div>'
            if chart.get('meaning'):
                charts += '<p class="metric-meaning">'+bi(chart['meaning'])+'</p>'
            charts += '<p class="chart-context">'+bi(chart['note'])+'</p>'
            def number(value):return f'{value:,.4f}'.rstrip('0').rstrip('.') if value%1 else f'{value:,.0f}'
            if direction:
                target=min(values) if direction=='lower' else max(values)
                chosen=[row for row in chart['rows'] if row[2]==target]
                labels=[', '.join(row[0] for row in chosen),'، '.join(row[1] for row in chosen)]
                charts += '<div class="chart-reading">'+(pair('Lowest reported value: ','کمترین مقدار گزارش‌شده: ') if direction=='lower' else pair('Highest reported value: ','بیشترین مقدار گزارش‌شده: '))+bi(labels)+f' <bdi>{number(target)}</bdi> '+bi(chart['value_unit'])+'</div>'
                ref=chart['rows'][reference]
                charts += '<p class="chart-reference">'+pair('Reference for row differences: ','مرجع محاسبه اختلاف ردیف‌ها: ')+bi(ref[:2])+f' (<bdi>{number(ref[2])}</bdi> '+bi(chart['value_unit'])+'). '+pair('Difference = row − reference; not a significance test.','اختلاف = ردیف منهای مرجع؛ آزمون معناداری نیست.')+'</p>'
            is_metrics=chart['kind']=='metrics'
            if not is_metrics:
                steps=chart.get('axis_steps',4)
                charts += '<div class="chart-axis" dir="ltr">'+''.join(f'<span>{number(low+span*j/steps)}</span>' for j in range(steps+1))+'</div>'
            charts += '<div class="metric-cards">' if is_metrics else '<div class="chart-rows">'
            for row_index,(en, fa, value) in enumerate(chart['rows']):
                left = (min(0, value)-low)/span*100
                width = abs(value)/span*100
                charts += '<div class="chart-row'+(' metric-card' if is_metrics else '')+'"><div class="chart-label">'+bi([en, fa])+'</div><div class="chart-value"><bdi>'+number(value)+'</bdi> <small>'+bi(chart['value_unit'])+'</small></div>'
                if not is_metrics:
                    bar_class=' chart-bar-reference' if row_index==reference else ' chart-bar-negative' if value<0 else ''
                    charts += f'<div class="chart-track" style="--grid-step:{100/steps:.5f}%" aria-hidden="true" dir="ltr"><span class="chart-zero" style="left:{zero:.5f}%"></span><span class="chart-bar{bar_class}" style="left:{left:.5f}%;width:{width:.5f}%"></span></div>'
                if direction:
                    delta=value-values[reference]
                    charts += '<div class="chart-delta">'+(pair('Reference','مرجع') if row_index==reference else '<bdi>'+('+' if delta>0 else '−' if delta<0 else '')+number(abs(round(delta,8)))+'</bdi> '+bi(chart['delta_unit']))+'</div>'
                charts += '</div>'
            charts += '</div>'+sources(chart['pages'])+'</figure>'
        charts += '</section>'
        path = out/f'{identity}.html'
        content = path.read_text(encoding='utf-8')
        content = content.replace('</head>', '<link rel="stylesheet" href="analysis-visuals.css"><script src="analysis-visuals.js" defer></script></head>', 1)
        content = content.replace('<article class="report">', '<article class="report">'+diagram+charts, 1)
        content = content.replace('<aside class="toc">', '<aside class="toc"><a href="#architecture-map">'+pair('Architecture', 'دیاگرام معماری')+'</a><a href="#metric-charts">'+pair('Metric charts', 'نمودار متریک‌ها')+'</a>', 1)
        temporary_path=path.with_suffix('.html.tmp')
        temporary_path.write_text(content, encoding='utf-8')
        temporary_path.replace(path)
    for asset in ('analysis-visuals.css', 'analysis-visuals.js'):
        (out/asset).write_text((root/'agent/lib/literature'/asset).read_text(encoding='utf-8'), encoding='utf-8')
    print(f'Added architecture diagrams and numerical chart sections to {len(data)} reports.')


render_analysis_visuals(ROOT, OUT, inventory, pair, esc)
