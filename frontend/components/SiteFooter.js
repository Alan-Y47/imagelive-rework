import config from '../config';

export default function SiteFooter({ className = '' }) {
    return <footer className={`site-credit-footer ${className}`.trim()}>
        <p><a href={config.sourceUrl} target="_blank" rel="noreferrer">ImageLive Rework</a> © Alan-Y47</p>
        <p>Licensed under GPLv3</p>
        <p><a href="https://beian.miit.gov.cn/?lang=zh-cn#/Integrated/index" target="_blank" rel="noreferrer">沪ICP备2026034505号-1</a></p>
    </footer>;
}
