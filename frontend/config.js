const trimTrailingSlash = (value) => value.replace(/\/+$/, '');

const config = {
    backendUrl: trimTrailingSlash(
        process.env.NEXT_PUBLIC_BACKEND_URL || 'https://image.alany47.com:47840'
    ),
    faviconpath: process.env.NEXT_PUBLIC_FAVICON_PATH || '/logo.svg',
    logopath: process.env.NEXT_PUBLIC_LOGO_PATH || '/logo.svg',
    headname: process.env.NEXT_PUBLIC_SITE_NAME || 'ImageLive 图片直播',
    copyright: process.env.NEXT_PUBLIC_COPYRIGHT || '© ImageLive',
    maintainer: process.env.NEXT_PUBLIC_MAINTAINER || '由 Alan-Y47 维护',
    sourceUrl: process.env.NEXT_PUBLIC_SOURCE_URL || 'https://github.com/Alan-Y47/imagelive-rework',
    ensureHTTPS: String(process.env.IMAGELIVE_ENSURE_HTTPS).toLowerCase() === 'true',
    sslcertpath: process.env.SSL_CERT_PATH || '/etc/imagelive/tls/fullchain.pem',
    sslkeypath: process.env.SSL_KEY_PATH || '/etc/imagelive/tls/privkey.pem',
    host: process.env.HOST || '0.0.0.0',
    port: Number(process.env.PORT || 47839)
};

export default config;
