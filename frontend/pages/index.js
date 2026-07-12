import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { Icon } from '@mdi/react';
import { mdiCalendarMonth, mdiMapMarker, mdiEye, mdiArrowRight } from '@mdi/js';
import config from '../config';

export default function Home() {
    const router = useRouter();
    const [activities, setActivities] = useState([]);
    useEffect(() => {
        fetch(`${config.backendUrl}/frontgetactivities`, { credentials: 'include' })
            .then(response => response.ok ? response.json() : Promise.reject())
            .then(rows => setActivities(rows.map(row => ({ name: row[0], label: row[1], date: row[2], views: row[3], location: row[6] }))))
            .catch(() => setActivities([]));
    }, []);

    return <main className="home-page page-enter">
        <header className="home-hero"><img src={config.logopath} alt="ImageLive" /><div><span className="eyebrow">IMAGELIVE</span><h1>每一刻，都值得被好好收藏。</h1><p>选择一个活动，进入它正在生长的影像故事。</p></div></header>
        <section className="activity-list">{activities.map((activity, index) => <article className="activity-story-card" key={activity.name} onClick={() => router.push(`/activities/${activity.name}?loadScreen=false`)} style={{ animationDelay: `${index * 50}ms` }}>
            <div className="story-cover"><img src={`${config.backendUrl}/getCoverImage?selectedActivity=${encodeURIComponent(activity.name)}`} alt="" onError={event => event.currentTarget.style.display = 'none'} /><div className="story-cover-fallback">{(activity.label || activity.name).slice(0, 1)}</div></div>
            <div className="story-body"><span className="story-date"><Icon path={mdiCalendarMonth} size={.72} /> {activity.date}</span><h2>{activity.label || activity.name}</h2><p><Icon path={mdiMapMarker} size={.72} /> {activity.location || '活动现场'}</p><div><span><Icon path={mdiEye} size={.72} /> {activity.views}</span><span className="story-open">打开相册 <Icon path={mdiArrowRight} size={.78} /></span></div></div>
        </article>)}</section>
        {!activities.length && <section className="album-empty"><h2>暂无公开活动</h2><p>活动创建后会显示在这里。</p></section>}
        <footer className="album-footer"><img src={config.logopath} alt="" /><span>{config.copyright}</span><a href={config.sourceUrl} target="_blank" rel="noreferrer">ImageLive</a></footer>
    </main>;
}
