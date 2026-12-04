const basePath = process.env.PAGES_BASE_PATH ?? "/full-disk-and-ar";

/** @type {import('next').NextConfig} */
export default {
  output: "export",
  basePath,
  trailingSlash: true,
  reactStrictMode: true,
  images: { unoptimized: true },
  env: { NEXT_PUBLIC_PAGES_BASE_PATH: basePath }
};
