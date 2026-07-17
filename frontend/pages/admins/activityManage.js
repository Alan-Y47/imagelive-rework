import { useEffect, useMemo, useState } from 'react';
import config from '../../config';
import withAuth from '../../contexts/withAuth';

const fieldLabels = ['活动名称', '显示名称', '日期', '地点', '浏览量', '分享', '可见性'];
const fieldNames = ['name', 'label', 'date', 'location', 'views', 'shares', 'visibility'];
const visibilityLabels = { public: '公开', unlisted: '不公开', private: '私密' };
const visibilityHelp = {
    public: '显示在所有访客的首页，任何人都可访问。',
    unlisted: '默认选项。只有通过分享链接获得权限的访客可访问，之后会出现在其首页。',
    private: '访客无法访问；仅后台可管理。',
};

const api = (path, options = {}) => fetch(`${config.backendUrl}${path}`, {
    credentials: 'include',
    ...options,
});

const copyText = async value => {
    if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(value);
    const input = document.createElement('textarea');
    input.value = value; input.style.position = 'fixed'; input.style.opacity = '0';
    document.body.appendChild(input); input.select(); document.execCommand('copy'); input.remove();
};

function CoverEditor({ name, label, onDone }) {
    const [open, setOpen] = useState(false);
    const [file, setFile] = useState(null);
    const [preview, setPreview] = useState('');
    const [saving, setSaving] = useState(false);

    const chooseFile = event => {
        const selected = event.target.files?.[0];
        if (!selected) return;
        setFile(selected);
        setPreview(URL.createObjectURL(selected));
    };

    const save = async () => {
        if (!file) return;
        setSaving(true);
        const body = new FormData();
        body.append('name', name);
        body.append('cover', file);
        const response = await api('/updateActivityCover', { method: 'POST', body });
        const data = await response.json().catch(() => ({}));
        setSaving(false);
        if (!response.ok) return alert(data.detail || '封面保存失败');
        setOpen(false);
        setFile(null);
        setPreview('');
        onDone();
    };

    return <>
        <button className="soft-button" onClick={() => setOpen(true)}>修改封面</button>
        {open && <div className="modal-backdrop" onMouseDown={() => setOpen(false)}>
            <section className="cover-modal" onMouseDown={event => event.stopPropagation()}>
                <span className="eyebrow">COVER ART</span>
                <h2>{label || name} 的封面</h2>
                <p>未设置封面的活动也可在这里补充。支持 JPG、PNG。</p>
                <label className="cover-picker">
                    <input type="file" accept="image/jpeg,image/png" onChange={chooseFile} />
                    <span>{file ? file.name : '选择封面图片'}</span>
                </label>
                {(preview || name) && <img className="cover-preview" src={preview || `${config.backendUrl}/getCoverImage?selectedActivity=${name}`} alt="封面预览" onError={event => event.currentTarget.style.display = 'none'} />}
                <div className="modal-actions"><button className="text-button" onClick={() => setOpen(false)}>取消</button><button className="primary-button" disabled={!file || saving} onClick={save}>{saving ? '保存中…' : '保存封面'}</button></div>
            </section>
        </div>}
    </>;
}

function ActivityCard({ activity, refresh, coverRevision }) {
    const [draft, setDraft] = useState(activity);
    const [editing, setEditing] = useState(false);
    const [saving, setSaving] = useState(false);
    const [copying, setCopying] = useState(false);
    const [copied, setCopied] = useState(false);

    useEffect(() => setDraft(activity), [activity]);

    const update = (index, value) => setDraft(current => current.map((item, itemIndex) => itemIndex === index ? value : item));
    const save = async () => {
        setSaving(true);
        const changed = fieldNames.map((field, index) => ({ field, value: draft[index] })).filter((item, index) => item.value !== activity[index]);
        for (const item of changed) {
            const response = await api('/updateActivity', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...item, id: activity[0] }) });
            if (!response.ok) { setSaving(false); return alert('活动信息保存失败'); }
        }
        setSaving(false); setEditing(false); refresh();
    };
    const remove = async () => {
        if (!window.confirm(`删除“${activity[1] || activity[0]}”及其全部图片？此操作无法撤销。`)) return;
        const response = await api('/deleteActivity', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: activity[0] }) });
        if (!response.ok) return alert('删除失败');
        refresh();
    };
    const copyShareLink = async () => {
        setCopying(true); setCopied(false);
        const response = await api(`/shareActivity?name=${encodeURIComponent(activity[0])}`, { method: 'POST' });
        const data = await response.json().catch(() => ({}));
        if (!response.ok || !data.share_url) { setCopying(false); return alert(data.detail || '分享链接生成失败'); }
        try { await copyText(data.share_url); setCopied(true); } catch { alert('复制失败，请检查浏览器剪贴板权限'); }
        setCopying(false);
    };

    return <article className="activity-admin-card">
        <div className="activity-cover"><img src={`${config.backendUrl}/getCoverImage?selectedActivity=${activity[0]}&v=${coverRevision}`} alt="" onLoad={event => { event.currentTarget.style.display = 'block'; event.currentTarget.nextElementSibling.style.display = 'none'; }} onError={event => { event.currentTarget.style.display = 'none'; event.currentTarget.nextElementSibling.style.display = ''; }} /><span>{activity[1] || activity[0]}</span></div>
        <div className="activity-card-body">
            {editing ? <div className="activity-fields">{draft.map((value, index) => <label key={fieldNames[index]}>{fieldLabels[index]}{fieldNames[index] === 'visibility' ? <><select value={value || 'unlisted'} onChange={event => update(index, event.target.value)}>{Object.entries(visibilityLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select><small>{visibilityHelp[value || 'unlisted']}</small></> : <input type={fieldNames[index] === 'date' ? 'date' : ([4, 5].includes(index) ? 'number' : 'text')} min={[4, 5].includes(index) ? '0' : undefined} step={[4, 5].includes(index) ? '1' : undefined} value={value ?? ''} onChange={event => update(index, event.target.value)} disabled={index === 0} />}</label>)}</div> : <><div className="activity-title-row"><h2>{activity[1] || activity[0]}</h2><span className={`visibility-chip ${activity[6] || 'unlisted'}`}>{visibilityLabels[activity[6]] || '不公开'}</span></div><p>{activity[2]} · {activity[3]}</p><div className="activity-meta"><span>浏览 {activity[4]}</span><span>↗ {activity[5]}</span><code>{activity[0]}</code></div></>}
            <div className="card-actions"><CoverEditor name={activity[0]} label={activity[1]} onDone={refresh} />{!editing && activity[6] !== 'private' && <button className="soft-button" onClick={copyShareLink} disabled={copying}>{copying ? '生成中…' : copied ? '链接已复制' : '复制分享链接'}</button>}{editing ? <><button className="text-button" onClick={() => { setDraft(activity); setEditing(false); }}>取消</button><button className="primary-button" onClick={save} disabled={saving}>{saving ? '保存中…' : '保存信息'}</button></> : <><button className="soft-button" onClick={() => setEditing(true)}>编辑信息</button><button className="danger-button" onClick={remove}>删除</button></>}</div>
        </div>
    </article>;
}

function AddActivity({ refresh }) {
    const [open, setOpen] = useState(false);
    const [form, setForm] = useState({ name: '', label: '', date: '', location: '', visibility: 'unlisted' });
    const [cover, setCover] = useState(null);
    const submit = async event => {
        event.preventDefault();
        const body = new FormData();
        Object.entries(form).forEach(([key, value]) => body.append(key, value));
        body.append('shares', '0'); if (cover) body.append('cover', cover);
        const response = await api('/addActivity', { method: 'POST', body });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) return alert(data.detail || '创建活动失败');
        setOpen(false); setForm({ name: '', label: '', date: '', location: '', visibility: 'unlisted' }); setCover(null); refresh();
    };
    return <><button className="primary-button add-activity" onClick={() => setOpen(true)}>＋ 新建活动</button>{open && <div className="modal-backdrop"><form className="cover-modal" onSubmit={submit}><span className="eyebrow">NEW ACTIVITY</span><h2>创建活动相册</h2><div className="activity-fields">{[['name','活动名称（ASCII）'],['label','显示名称'],['date','日期'],['location','地点']].map(([key,label]) => <label key={key}>{label}<input required type={key === 'date' ? 'date' : 'text'} value={form[key]} onChange={event => setForm({ ...form, [key]: event.target.value })} /></label>)}<label>可见性<select value={form.visibility} onChange={event => setForm({ ...form, visibility: event.target.value })}>{Object.entries(visibilityLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select><small>{visibilityHelp[form.visibility]}</small></label></div><label className="cover-picker"><input type="file" accept="image/jpeg,image/png" onChange={event => setCover(event.target.files?.[0] || null)} /><span>{cover?.name || '可选：上传封面'}</span></label><div className="modal-actions"><button type="button" className="text-button" onClick={() => setOpen(false)}>取消</button><button className="primary-button">创建活动</button></div></form></div>}</>;
}

function ActivityManage() {
    const [activities, setActivities] = useState([]);
    const [query, setQuery] = useState('');
    const [coverRevision, setCoverRevision] = useState(Date.now());
    const refresh = async () => { const response = await api('/getActivities'); const data = await response.json(); setActivities(data.activities || []); setCoverRevision(Date.now()); };
    useEffect(() => { refresh().catch(() => alert('活动列表加载失败')); }, []);
    const visible = useMemo(() => activities.filter(item => `${item[0]} ${item[1]} ${item[3]}`.toLowerCase().includes(query.toLowerCase())), [activities, query]);
    return <main className="admin-page page-enter"><header className="admin-page-header"><div><span className="eyebrow">ACTIVITY STUDIO</span><h1>活动管理</h1><p>维护活动信息、浏览量、封面与可见范围。</p></div><div className="header-actions"><input className="admin-search" value={query} onChange={event => setQuery(event.target.value)} placeholder="搜索活动" /><AddActivity refresh={refresh} /></div></header><div className="activity-admin-grid">{visible.map(activity => <ActivityCard key={activity[0]} activity={activity} refresh={refresh} coverRevision={coverRevision} />)}</div>{visible.length === 0 && <div className="empty-state">没有匹配的活动</div>}</main>;
}

export default withAuth(ActivityManage);
