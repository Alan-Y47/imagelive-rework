import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { Icon } from '@mdi/react';
import { mdiAccountCogOutline, mdiImageMultipleOutline, mdiCloudUploadOutline, mdiCalendarEditOutline, mdiChartTimelineVariant, mdiLogout } from '@mdi/js';
import config from '../config';
import { useAuth } from '../contexts/AuthContext';
import withAuth from '../contexts/withAuth';
import SiteFooter from '../components/SiteFooter';

const pages = [
    ['accountManage', '账号管理', mdiAccountCogOutline],
    ['imageManage', '图片管理', mdiImageMultipleOutline],
    ['imageUpload', '图片上传', mdiCloudUploadOutline],
    ['activityManage', '活动管理', mdiCalendarEditOutline],
    ['activityStats', '项目统计', mdiChartTimelineVariant],
];

function Admin({ user }) {
    const router = useRouter();
    const { setUser } = useAuth();
    const [currentPage, setCurrentPage] = useState('accountManage');
    useEffect(() => {
        const timer = setInterval(() => fetch(`${config.backendUrl}/check-login`, { credentials: 'include' }).then(response => !response.ok && router.reload()).catch(() => {}), 30000);
        return () => clearInterval(timer);
    }, [router]);
    const logout = async () => {
        await fetch(`${config.backendUrl}/logout`, { credentials: 'include' });
        setUser(null); router.replace('/login');
    };
    return <main className="admin-shell page-enter">
        <aside className="admin-sidebar"><div className="admin-brand"><img src={config.logopath} alt="" /><div><strong>ImageLive</strong><span>管理工作台</span></div></div><nav>{pages.map(([id, label, icon]) => <button key={id} className={currentPage === id ? 'nav-item active' : 'nav-item'} onClick={() => setCurrentPage(id)}><Icon path={icon} size={.85} />{label}</button>)}</nav><div className="admin-user"><span>已登录为</span><strong>{user}</strong><button className="text-button" onClick={logout}><Icon path={mdiLogout} size={.75} />退出登录</button></div></aside>
        <section className="admin-workspace"><header><div><span className="eyebrow">WORKSPACE</span><h1>{pages.find(item => item[0] === currentPage)?.[1]}</h1></div><span className="admin-mobile-user">{user}</span></header><div className="admin-frame-card"><iframe title="管理内容" src={`/admins/${currentPage}`} /></div><SiteFooter className="admin-credit-footer" /></section>
    </main>;
}

export default withAuth(Admin);
