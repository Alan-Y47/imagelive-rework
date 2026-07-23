import { useEffect, useRef, useState } from 'react';
import config from '../../config';
import withAuth from '../../contexts/withAuth';

const fetchActivities = () => fetch(`${config.backendUrl}/getActivities`, { credentials: 'include' }).then(response => response.json()).then(data => data.activities.map(([activityName, activityLabel]) => ({ activityName, activityLabel: activityLabel || activityName })));
const uploadImages = formData => fetch(`${config.backendUrl}/uploadImages`, { method: 'POST', credentials: 'include', headers: { Accept: 'application/json' }, body: formData }).then(response => response.json());

function ImageUpload() {
    const [activities, setActivities] = useState([]);
    const [selectedActivity, setSelectedActivity] = useState('');
    const [selectedFiles, setSelectedFiles] = useState([]);
    const [previews, setPreviews] = useState([]);
    const [status, setStatus] = useState('');
    const [uploading, setUploading] = useState(false);
    const inputRef = useRef(null);
    useEffect(() => { fetchActivities().then(setActivities).catch(() => setStatus('活动列表加载失败。')); }, []);
    useEffect(() => () => previews.forEach(item => URL.revokeObjectURL(item.url)), [previews]);
    const choose = files => {
        const next = Array.from(files || []);
        previews.forEach(item => URL.revokeObjectURL(item.url));
        setSelectedFiles(next);
        setPreviews(next.map(file => ({ file, url: URL.createObjectURL(file) })));
        setStatus('');
    };
    const upload = async () => {
        if (!selectedActivity) return setStatus('请先选择图片所属的活动。');
        if (!selectedFiles.length) return setStatus('请先选择要上传的图片。');
        setUploading(true); setStatus('');
        const body = new FormData();
        selectedFiles.forEach(file => body.append('files', file));
        body.append('activity_name', selectedActivity);
        try {
            const result = await uploadImages(body);
            if (!result.success) throw new Error(result.detail || '未知错误');
            setStatus(`已成功上传 ${selectedFiles.length} 张图片。`);
            previews.forEach(item => URL.revokeObjectURL(item.url));
            setSelectedFiles([]); setPreviews([]);
            if (inputRef.current) inputRef.current.value = '';
        } catch (error) { setStatus(`上传失败：${error.message}`); }
        finally { setUploading(false); }
    };
    return <main className="admin-page page-enter upload-layout"><header className="admin-page-header"><div><span className="eyebrow">MEDIA INTAKE</span><h1>图片上传</h1><p>选择活动后批量上传 JPG、PNG、HEIC、HEIF 或 HIF 图片。</p></div></header><section className="management-card"><div className="upload-toolbar"><label className="form-field">所属活动<select className="upload-activity-select" value={selectedActivity} onChange={event => setSelectedActivity(event.target.value)}><option value="">请选择活动</option>{activities.map(activity => <option key={activity.activityName} value={activity.activityName}>{activity.activityLabel}</option>)}</select></label><button className="primary-button" disabled={uploading || !selectedFiles.length} onClick={upload}>{uploading ? '上传中…' : `上传${selectedFiles.length ? `（${selectedFiles.length}）` : ''}`}</button></div><label className="upload-dropzone"><input ref={inputRef} type="file" multiple accept=".jpg,.jpeg,.png,.heic,.heif,.hif,image/heic,image/heif" onChange={event => choose(event.target.files)} /><span><strong>{selectedFiles.length ? `已选择 ${selectedFiles.length} 张图片` : '选择图片或拖入此处'}</strong><small>支持多选；上传前可在下方预览。</small></span></label>{status && <p className={`upload-status ${status.startsWith('已成功') ? 'success' : 'error'}`}>{status}</p>}</section>{previews.length > 0 && <section className="management-card"><div className="management-card-head"><div><h2>上传预览</h2><p>共 {previews.length} 张，确认活动无误后提交。</p></div><button className="text-button" onClick={() => choose([])}>清空</button></div><div className="preview-grid">{previews.map(({ file, url }) => <div className="preview-tile" key={url}><img src={url} alt={file.name} /><span>{file.name}</span></div>)}</div></section>}</main>;
}
export default withAuth(ImageUpload);
