import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import { Icon } from '@mdi/react';
import { mdiArrowLeft, mdiDownload } from '@mdi/js';
import config from '../config';

export default function Imageview() {
    const router = useRouter();
    const { activity, imageId } = router.query;
    const [size, setSize] = useState('');
    useEffect(() => { if (imageId) fetch(`${config.backendUrl}/getImagesize?imageId=${encodeURIComponent(imageId)}`, { credentials: 'include' }).then(response => response.ok ? response.json() : Promise.reject()).then(data => setSize(`${(data.size / 1024).toFixed(2)} MB`)).catch(() => {}); }, [imageId]);
    if (!activity || !imageId) return <main className="album-loading">正在打开照片…</main>;
    return <main className="photo-view page-enter"><button className="photo-back" onClick={() => router.push(`/activities/${encodeURIComponent(activity)}?loadScreen=false`)}><Icon path={mdiArrowLeft} size={.85} /> 返回相册</button><img src={`${config.backendUrl}/image/${encodeURIComponent(imageId)}`} alt="活动照片" /><div className="photo-view-bar"><span>原图 {size && `· ${size}`}</span><a className="primary-button" href={`${config.backendUrl}/imagedownload/${encodeURIComponent(imageId)}`}><Icon path={mdiDownload} size={.78} /> 保存原图</a></div></main>;
}
