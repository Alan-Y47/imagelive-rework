import { useCallback, useEffect, useMemo, useState } from 'react';
import config from '../../config';

const GRANULARITIES = [
    ['1m', '1 分钟'], ['5m', '5 分钟'], ['30m', '30 分钟'],
    ['1h', '1 小时'], ['6h', '6 小时'], ['1d', '1 天']
];
const DAY = 24 * 60 * 60 * 1000;

const apiFetch = (path, options = {}) => fetch(`${config.backendUrl}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options
});

function formatTraffic(bytes) {
    if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
    if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
    if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${Math.round(bytes)} B`;
}

function niceMaximum(value) {
    if (value <= 1) return 1;
    const magnitude = 10 ** Math.floor(Math.log10(value));
    const normalized = value / magnitude;
    const step = normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10;
    return step * magnitude;
}

function spacedIndexes(length, desired = 5) {
    if (!length) return [];
    if (length === 1) return [0];
    const count = Math.min(desired, length);
    return [...new Set(Array.from({ length: count }, (_, index) =>
        Math.round(index * (length - 1) / (count - 1))
    ))];
}

function timeLabel(time, span, grain, detailed = false) {
    const date = new Date(time);
    const includeYear = span >= 365 * DAY;
    const includeTime = detailed || (grain !== '1d' && span < 7 * DAY);
    return new Intl.DateTimeFormat('zh-CN', {
        ...(includeYear ? { year: 'numeric' } : {}),
        month: 'numeric',
        day: 'numeric',
        ...(includeTime ? { hour: '2-digit', minute: '2-digit', hour12: false } : {})
    }).format(date);
}

function LineChart({ points, valueKey, color, valueFormatter, grain }) {
    const [hoveredIndex, setHoveredIndex] = useState(null);
    const width = 920;
    const height = 320;
    const padding = { top: 24, right: 24, bottom: 52, left: 72 };
    const values = points.map(point => Number(point[valueKey] || 0));
    const times = points.map(point => new Date(point.time).getTime());
    const firstTime = times[0] || Date.now();
    const lastTime = times[times.length - 1] || firstTime;
    const timeSpan = Math.max(1, lastTime - firstTime);
    const maximum = niceMaximum(Math.max(...values, 0) * 1.08);
    const innerWidth = width - padding.left - padding.right;
    const innerHeight = height - padding.top - padding.bottom;
    const xFor = index => padding.left + (times.length <= 1 ? innerWidth / 2 : ((times[index] - firstTime) / timeSpan) * innerWidth);
    const yFor = value => padding.top + innerHeight - (value / maximum) * innerHeight;
    const path = points.map((point, index) =>
        `${index === 0 ? 'M' : 'L'} ${xFor(index).toFixed(2)} ${yFor(values[index]).toFixed(2)}`
    ).join(' ');
    const ticks = [0, .25, .5, .75, 1];
    const labelIndexes = spacedIndexes(points.length);
    const hoveredPoint = hoveredIndex === null ? null : points[hoveredIndex];
    const handleMove = event => {
        const clientX = event.clientX ?? event.touches?.[0]?.clientX;
        if (clientX === undefined || points.length === 0) return;
        const svg = event.currentTarget;
        const svgPoint = svg.createSVGPoint();
        svgPoint.x = clientX;
        svgPoint.y = event.clientY ?? event.touches?.[0]?.clientY ?? 0;
        const point = svgPoint.matrixTransform(svg.getScreenCTM().inverse());
        const targetTime = firstTime + Math.max(0, Math.min(1, (point.x - padding.left) / innerWidth)) * timeSpan;
        let closest = 0;
        for (let index = 1; index < times.length; index += 1) {
            if (Math.abs(times[index] - targetTime) < Math.abs(times[closest] - targetTime)) closest = index;
        }
        setHoveredIndex(closest);
    };

    return (
        <div className="chart-wrap">
            {points.length === 0 ? <div className="empty-state">暂无统计数据</div> : (
                <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="项目统计折线图" onMouseMove={handleMove} onMouseLeave={() => setHoveredIndex(null)} onTouchMove={handleMove}>
                    <defs>
                        <linearGradient id={`area-${valueKey}`} x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0" stopColor={color} stopOpacity="0.28" />
                            <stop offset="1" stopColor={color} stopOpacity="0.02" />
                        </linearGradient>
                    </defs>
                    {ticks.map(tick => {
                        const y = padding.top + innerHeight * (1 - tick);
                        return <g key={tick}>
                            <line x1={padding.left} x2={width - padding.right} y1={y} y2={y} className="chart-grid" />
                            <text x={padding.left - 12} y={y + 4} textAnchor="end" className="chart-label">
                                {valueFormatter(maximum * tick)}
                            </text>
                        </g>;
                    })}
                    <path d={`${path} L ${xFor(points.length - 1)} ${padding.top + innerHeight} L ${xFor(0)} ${padding.top + innerHeight} Z`}
                        fill={`url(#area-${valueKey})`} />
                    <path d={path} fill="none" stroke={color} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
                    {hoveredPoint && <g className="chart-tooltip">
                        <line x1={xFor(hoveredIndex)} x2={xFor(hoveredIndex)} y1={padding.top} y2={padding.top + innerHeight} stroke={color} strokeOpacity=".35" strokeDasharray="4 5" />
                        <circle cx={xFor(hoveredIndex)} cy={yFor(values[hoveredIndex])} r="6" fill="#fff" stroke={color} strokeWidth="3" />
                        <g transform={`translate(${Math.min(width - 210, Math.max(padding.left, xFor(hoveredIndex) - 92))} ${Math.max(8, yFor(values[hoveredIndex]) - 62)})`}>
                            <rect width="184" height="48" rx="12" fill="#1d1b20" fillOpacity=".94" />
                            <text x="12" y="19" fill="#fff" fontSize="12">{timeLabel(hoveredPoint.time, timeSpan, grain, true)}</text>
                            <text x="12" y="37" fill="#eaddff" fontSize="14" fontWeight="700">{valueKey === 'viewers' ? `${Math.round(hoveredPoint[valueKey] || 0)} 人` : formatTraffic(hoveredPoint[valueKey] || 0)}</text>
                        </g>
                    </g>}
                    {labelIndexes.map(index => (
                        <text key={index} x={xFor(index)} y={height - 18}
                            textAnchor={index === 0 ? 'start' : index === points.length - 1 ? 'end' : 'middle'}
                            className="chart-label">
                            {timeLabel(points[index].time, timeSpan, grain)}
                        </text>
                    ))}
                </svg>
            )}
        </div>
    );
}

function GrainButtons({ value, onChange }) {
    return <div className="grain-switch" aria-label="时间粒度">
        {GRANULARITIES.map(([key, label]) => (
            <button key={key} className={value === key ? 'active' : ''} onClick={() => onChange(key)}>{label}</button>
        ))}
    </div>;
}

export default function ActivityStats() {
    const [activities, setActivities] = useState([]);
    const [selectedActivity, setSelectedActivity] = useState('');
    const [viewerGrain, setViewerGrain] = useState('5m');
    const [trafficGrain, setTrafficGrain] = useState('5m');
    const [viewerPoints, setViewerPoints] = useState([]);
    const [trafficPoints, setTrafficPoints] = useState([]);
    const [downloadLimit, setDownloadLimit] = useState('50');
    const [message, setMessage] = useState('');
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        Promise.all([
            apiFetch('/getActivities').then(response => response.ok ? response.json() : Promise.reject()),
            apiFetch('/admin/settings/download-limit').then(response => response.ok ? response.json() : Promise.reject())
        ]).then(([activityData, settings]) => {
            const list = activityData.activities || [];
            setActivities(list);
            if (list.length) setSelectedActivity(list[0][0]);
            setDownloadLimit(String(settings.limit_mbps));
        }).catch(() => setMessage('无法加载项目或限速设置，请确认管理员登录状态。'));
    }, []);

    const loadSeries = useCallback(async (grain, setter) => {
        if (!selectedActivity) return;
        setLoading(true);
        try {
            const response = await apiFetch(`/admin/activity-stats?activity_name=${encodeURIComponent(selectedActivity)}&granularity=${grain}`);
            if (!response.ok) throw new Error();
            const data = await response.json();
            setter(data.points || []);
        } catch {
            setMessage('统计数据加载失败。');
        } finally {
            setLoading(false);
        }
    }, [selectedActivity]);

    useEffect(() => { loadSeries(viewerGrain, setViewerPoints); }, [loadSeries, viewerGrain]);
    useEffect(() => { loadSeries(trafficGrain, setTrafficPoints); }, [loadSeries, trafficGrain]);

    const selectedLabel = useMemo(() =>
        activities.find(activity => activity[0] === selectedActivity)?.[1] || selectedActivity,
    [activities, selectedActivity]);

    const saveLimit = async () => {
        setMessage('');
        const response = await apiFetch('/admin/settings/download-limit', {
            method: 'PUT', body: JSON.stringify({ limit_mbps: Number(downloadLimit) })
        });
        const data = await response.json().catch(() => ({}));
        setMessage(response.ok ? `下载限速已更新为 ${data.limit_mbps} Mbps。` : (data.detail || '保存失败。'));
    };

    return (
        <main className="stats-page page-enter">
            <div className="page-heading">
                <div><span className="eyebrow">ANALYTICS</span><h1>项目统计</h1><p>图表按真实数据范围展示，并按所选粒度自动限制时间窗口。</p></div>
                <label className="project-picker">项目
                    <select value={selectedActivity} onChange={event => setSelectedActivity(event.target.value)}>
                        {activities.map(activity => <option key={activity[0]} value={activity[0]}>{activity[1]}（{activity[0]}）</option>)}
                    </select>
                </label>
            </div>

            {message && <div className="notice">{message}</div>}
            <section className="setting-card">
                <div><h2>单用户下载限速</h2><p>登录用户按账号聚合，访客按 IP 聚合；多个并发下载共享同一上限。</p></div>
                <div className="limit-control"><input type="number" min="1" max="10000" step="1" value={downloadLimit}
                    onChange={event => setDownloadLimit(event.target.value)} /><span>Mbps</span><button onClick={saveLimit}>保存</button></div>
            </section>

            <section className="chart-card">
                <div className="card-heading"><div><span className="metric-dot viewer" /><h2>{selectedLabel || '项目'}观看人数</h2></div>{loading && <span>更新中…</span>}</div>
                <LineChart points={viewerPoints} valueKey="viewers" color="#6750a4" valueFormatter={value => String(Math.round(value))} grain={viewerGrain} />
                <GrainButtons value={viewerGrain} onChange={setViewerGrain} />
            </section>

            <section className="chart-card">
                <div className="card-heading"><div><span className="metric-dot traffic" /><h2>{selectedLabel || '项目'}消耗流量</h2></div>{loading && <span>更新中…</span>}</div>
                <LineChart points={trafficPoints} valueKey="traffic_bytes" color="#006c4c" valueFormatter={formatTraffic} grain={trafficGrain} />
                <GrainButtons value={trafficGrain} onChange={setTrafficGrain} />
            </section>
        </main>
    );
}
