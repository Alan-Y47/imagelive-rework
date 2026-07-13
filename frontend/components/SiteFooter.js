import config from '../config';

export default function SiteFooter({ className = '' }) {
    return <footer className={`site-credit-footer ${className}`.trim()}>
        <p><a href={config.sourceUrl} target="_blank" rel="noreferrer">ImageLive Rework</a> © Alan-Y47</p>
        <p>Based on <a href="https://github.com/HJDCZY/ImageLive" target="_blank" rel="noreferrer">ImageLive by HJDCZY</a></p>
        <p>Licensed under GPLv3</p>
    </footer>;
}
