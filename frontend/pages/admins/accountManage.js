import { useCallback, useEffect, useState } from 'react';
import withAuth from '../../contexts/withAuth';
import config from '../../config';

const api = (path, options = {}) => fetch(`${config.backendUrl}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options
});
const roleLabel = { admin: '管理员', contributer: '贡献者', user: '普通用户' };

function PasswordCard() {
    const [open, setOpen] = useState(false);
    const [oldPassword, setOldPassword] = useState('');
    const [newPassword, setNewPassword] = useState('');
    const [message, setMessage] = useState('');
    const [saving, setSaving] = useState(false);
    const submit = async event => {
        event.preventDefault();
        setSaving(true); setMessage('');
        const response = await api('/change-password', { method: 'POST', body: JSON.stringify({ oldPassword, newPassword }) });
        const data = await response.json().catch(() => ({}));
        setSaving(false);
        if (response.ok) { setMessage('密码已更新，请使用新密码重新登录。'); setOldPassword(''); setNewPassword(''); }
        else setMessage(data.detail || '密码更新失败。');
    };
    return <section className="management-card">
        <div className="management-card-head"><div><span className="eyebrow">SECURITY</span><h2>账户安全</h2><p>定期更新密码可以保护后台与活动资料。</p></div><button className="soft-button" onClick={() => setOpen(value => !value)}>{open ? '收起' : '修改本账号密码'}</button></div>
        {open && <form onSubmit={submit} className="form-grid"><label className="form-field">原密码<input required type="password" value={oldPassword} onChange={event => setOldPassword(event.target.value)} /></label><label className="form-field">新密码（至少 8 位）<input required minLength="8" type="password" value={newPassword} onChange={event => setNewPassword(event.target.value)} /></label><div className="form-actions" style={{ gridColumn: '1 / -1' }}>{message && <span className="notice" style={{ margin: 0, marginRight: 'auto' }}>{message}</span>}<button className="primary-button" disabled={saving}>{saving ? '保存中…' : '保存新密码'}</button></div></form>}
    </section>;
}

function UserRow({ account, reload }) {
    const [role, setRole] = useState(account.auth);
    const [saving, setSaving] = useState(false);
    const updateRole = async () => {
        setSaving(true);
        const response = await api('/changeAuth', { method: 'POST', body: JSON.stringify({ username: account.username, newauth: role }) });
        const data = await response.json().catch(() => ({}));
        setSaving(false);
        if (!response.ok) return alert(data.detail || '权限更新失败');
        reload();
    };
    const remove = async () => {
        if (!window.confirm(`确定删除“${account.username}”吗？此操作无法撤销。`)) return;
        const response = await api('/deleteUser', { method: 'POST', body: JSON.stringify({ username: account.username }) });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) return alert(data.detail || '删除失败');
        reload();
    };
    return <div className="account-row"><div className="account-identity"><span className="account-avatar">{account.username.slice(0, 1).toUpperCase()}</span><div><strong>{account.username}</strong><small>后台账号</small></div><span className={`role-chip ${account.auth === 'admin' ? 'admin' : ''}`}>{roleLabel[account.auth] || account.auth}</span></div><div className="account-controls"><select value={role} onChange={event => setRole(event.target.value)}><option value="admin">管理员</option><option value="contributer">贡献者</option><option value="user">普通用户</option></select><button className="soft-button" disabled={saving || role === account.auth} onClick={updateRole}>{saving ? '保存中…' : '保存权限'}</button><button className="danger-button" onClick={remove}>删除</button></div></div>;
}

function TeamCard() {
    const [auth, setAuth] = useState('');
    const [accounts, setAccounts] = useState([]);
    const [loading, setLoading] = useState(true);
    const [form, setForm] = useState({ username: '', password: '', auth: 'user' });
    const [adding, setAdding] = useState(false);
    const load = useCallback(async () => {
        setLoading(true);
        const response = await api('/accountList');
        const data = response.ok ? await response.json() : null;
        setAccounts((data?.users || []).map(([username, userAuth]) => ({ username, auth: userAuth })));
        setLoading(false);
    }, []);
    useEffect(() => { api('/getauth').then(response => response.json()).then(data => setAuth(data.auth || '')).catch(() => {}); load(); }, [load]);
    const add = async event => {
        event.preventDefault();
        setAdding(true);
        const response = await api('/addUser', { method: 'POST', body: JSON.stringify(form) });
        const data = await response.json().catch(() => ({}));
        setAdding(false);
        if (!response.ok) return alert(data.detail || '添加用户失败');
        setForm({ username: '', password: '', auth: 'user' }); load();
    };
    if (auth !== 'admin') return null;
    return <section className="management-card"><div className="management-card-head"><div><span className="eyebrow">TEAM ACCESS</span><h2>团队账号</h2><p>管理活动协作人员的后台访问权限。</p></div></div><div className="account-list">{loading ? <div className="empty-state">正在加载账号…</div> : accounts.map(account => <UserRow key={account.username} account={account} reload={load} />)}</div><form onSubmit={add} className="form-grid" style={{ marginTop: 18 }}><label className="form-field">用户名<input required value={form.username} onChange={event => setForm({ ...form, username: event.target.value })} /></label><label className="form-field">初始密码<input required minLength="8" type="password" value={form.password} onChange={event => setForm({ ...form, password: event.target.value })} /></label><label className="form-field">权限<select value={form.auth} onChange={event => setForm({ ...form, auth: event.target.value })}><option value="user">普通用户</option><option value="contributer">贡献者</option><option value="admin">管理员</option></select></label><div className="form-actions" style={{ alignItems: 'end' }}><button className="primary-button" disabled={adding}>{adding ? '创建中…' : '添加新用户'}</button></div></form></section>;
}

function AccountManage({ user }) {
    return <main className="admin-page page-enter account-layout"><header className="admin-page-header"><div><span className="eyebrow">ACCOUNT CENTER</span><h1>账号管理</h1><p>当前登录：{user}</p></div></header><PasswordCard /><TeamCard /></main>;
}
export default withAuth(AccountManage);
