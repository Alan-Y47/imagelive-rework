import { useRouter } from 'next/router';
import { useEffect, useMemo, useState } from 'react';
import { Icon } from '@mdi/react';
import { mdiCalendarMonth, mdiMapMarker, mdiEye, mdiThumbUp, mdiThumbUpOutline, mdiShareVariant, mdiArrowLeft, mdiImageMultiple } from '@mdi/js';
import config from '../../config';

const fetchApi = (path, options = {}) => fetch(`${config.backendUrl}${path}`, { credentials: 'include', ...options });

function formatDate(value) {
    if (!value) return '';
    return new Date(`${value}T00:00:00`).toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' });
}

export default function ActivityPage() {
    const router = useRouter();
    const slug = router.query.activityPage;
    const [activity, setActivity] = useState(null);
    const [images, setImages] = useState([]);
    const [cover, setCover] = useState('');
    const [error, setError] = useState('');
    const [loading, setLoading] = useState(true);
    const [layout, setLayout] = useState('gallery');
    const [sort, setSort] = useState('newest');
    const [columns, setColumns] = useState(3);
    const [liked, setLiked] = useState(new Set());
    const [likedActivity, setLikedActivity] = useState(false);
    const [shared, setShared] = useState(false);

    useEffect(() => {
        if (!slug) return;
        let active = true;
        const load = async () => {
            setLoading(true); setError('');
            try {
                const [activityResponse, imageResponse, coverResponse] = await Promise.all([
                    fetchApi(`/frontgetactivity/${encodeURIComponent(slug)}`),
                    fetchApi(`/getImagesFrontend/${encodeURIComponent(slug)}`),
                    fetchApi(`/getCoverImage?selectedActivity=${encodeURIComponent(slug)}`),
                ]);
                if (!activityResponse.ok) throw new Error('活动不存在或暂时不可访问');
                const activityData = await activityResponse.json();
                const imageData = imageResponse.ok ? await imageResponse.json() : { images: [] };
                if (!active || !activityData?.[0]) return;
                const row = activityData[0];
                setActivity({ name: row[0], label: row[1], date: row[2], views: row[3], likes: row[4], shares: row[5], location: row[6] });
                setImages(imageData.images || []);
                setCover(coverResponse.ok ? `${config.backendUrl}/getCoverImage?selectedActivity=${encodeURIComponent(slug)}` : '');
            } catch (loadError) {
                if (active) setError(loadError.message || '页面暂时无法加载');
            } finally { if (active) setLoading(false); }
        };
        load();
        return () => { active = false; };
    }, [slug]);

    useEffect(() => {
        if (!activity?.name) return;
        fetchApi(`/seeActivity?name=${encodeURIComponent(activity.name)}`).then(response => response.ok && setActivity(current => current ? { ...current, views: current.views + 1 } : current)).catch(() => {});
    }, [activity?.name]);

    useEffect(() => {
        if (!slug) return;
        const timer = setInterval(async () => {
            try {
                const response = await fetchApi(`/getImagesFrontend/${encodeURIComponent(slug)}`);
                const data = await response.json();
                if (data.success) setImages(data.images || []);
            } catch { /* Keep the existing gallery visible when polling fails. */ }
        }, 10000);
        return () => clearInterval(timer);
    }, [slug]);

    const sortedImages = useMemo(() => [...images].sort((left, right) => {
        if (sort === 'likes') return Number(right.likes || 0) - Number(left.likes || 0);
        const order = new Date(left.upload_time) - new Date(right.upload_time);
        return sort === 'oldest' ? order : -order;
    }), [images, sort]);

    const likeActivity = async () => {
        if (likedActivity || !activity) return;
        const response = await fetchApi(`/likeactivity?name=${encodeURIComponent(activity.name)}`, { headers: { isYouABrowser: 'yes' } });
        if (response.ok) { setLikedActivity(true); setActivity(current => ({ ...current, likes: current.likes + 1 })); }
    };
    const likeImage = async (imageId) => {
        if (liked.has(imageId)) return;
        const response = await fetchApi(`/likeimage?id=${encodeURIComponent(imageId)}`, { headers: { isYouABrowser: 'yes' } });
        if (!response.ok) return;
        setLiked(current => new Set([...current, imageId]));
        setImages(current => current.map(image => image.id === imageId ? { ...image, likes: Number(image.likes || 0) + 1 } : image));
    };
    const share = async () => {
        try { await navigator.clipboard.writeText(window.location.href); } catch { /* Clipboard may be unavailable in an embedded browser. */ }
        if (!shared && activity) {
            fetchApi(`/shareActivity?name=${encodeURIComponent(activity.name)}`).catch(() => {});
            setShared(true); setActivity(current => ({ ...current, shares: current.shares + 1 }));
        }
    };

    if (loading) return <main className="album-loading"><div className="album-loading-orb" /><p>正在打开相册…</p></main>;
    if (error || !activity) return <main className="album-loading"><h1>相册暂不可用</h1><p>{error}</p><button className="primary-button" onClick={() => router.push('/')}>返回活动列表</button></main>;

    return <main className="album-page page-enter">
        <section className="album-hero">
            {cover ? <img className="album-hero-image" src={cover} alt="" /> : <div className="album-hero-placeholder"><Icon path={mdiImageMultiple} size={3} /></div>}
            <div className="album-hero-shade" />
            <button className="album-back" onClick={() => router.push('/')}><Icon path={mdiArrowLeft} size={.85} /> 所有活动</button>
            <div className="album-hero-copy"><span className="album-kicker">PHOTO STORY</span><h1>{activity.label || activity.name}</h1><div className="album-details"><span><Icon path={mdiCalendarMonth} size={.75} />{formatDate(activity.date)}</span><span><Icon path={mdiMapMarker} size={.75} />{activity.location}</span></div></div>
        </section>

        <section className="album-toolbar">
            <div className="album-stats"><span><Icon path={mdiEye} size={.75} /> {activity.views}</span><button className={likedActivity ? 'is-active' : ''} onClick={likeActivity}><Icon path={likedActivity ? mdiThumbUp : mdiThumbUpOutline} size={.75} /> {activity.likes}</button><button className={shared ? 'is-active' : ''} onClick={share}><Icon path={mdiShareVariant} size={.75} /> {shared ? '链接已复制' : activity.shares}</button></div>
            <div className="album-controls"><label>排序<select value={sort} onChange={event => setSort(event.target.value)}><option value="newest">最新上传</option><option value="oldest">最早上传</option><option value="likes">最多点赞</option></select></label><label>展示<select value={layout} onChange={event => setLayout(event.target.value)}><option value="gallery">相册网格</option><option value="masonry">瀑布流</option></select></label><label>列数<select value={columns} onChange={event => setColumns(Number(event.target.value))}>{[2,3,4,5].map(value => <option key={value} value={value}>{value} 列</option>)}</select></label></div>
        </section>

        {sortedImages.length ? <section className={`album-gallery ${layout}`} style={{ '--album-columns': columns }}>
            {sortedImages.map((image, index) => <article className="album-photo" key={image.id} style={{ animationDelay: `${Math.min(index, 12) * 35}ms` }}>
                <button className="album-photo-open" onClick={() => router.push({ pathname: '/imageview', query: { activity: activity.name, imageId: image.id } })} aria-label="查看大图"><img src={`${config.backendUrl}${image.url}`} alt={`${activity.label || activity.name} 照片`} loading="lazy" /></button>
                <div className="album-photo-meta"><span>{image.upload_time}</span><button className={liked.has(image.id) ? 'is-active' : ''} onClick={() => likeImage(image.id)}><Icon path={liked.has(image.id) ? mdiThumbUp : mdiThumbUpOutline} size={.68} /> {image.likes || 0}</button></div>
            </article>)}
        </section> : <section className="album-empty"><Icon path={mdiImageMultiple} size={2.3} /><h2>照片即将出现</h2><p>摄影师上传并审核通过后，照片会自动加入这个相册。</p></section>}

        <footer className="album-footer"><img src={config.logopath} alt="" /><span>{config.copyright}</span><a href={config.sourceUrl} target="_blank" rel="noreferrer">ImageLive</a></footer>
    </main>;
}
