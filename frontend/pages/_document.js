import config from '../config';
import { Html, Head, Main, NextScript } from 'next/document'

export default function Document() {
    return (
      <Html>
        <Head>
          <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
          <link rel="icon" type="image/svg+xml" href={config.faviconpath} />
        </Head>
        <body>
          <Main />
          <NextScript />
        </body>
      </Html>
    )
}