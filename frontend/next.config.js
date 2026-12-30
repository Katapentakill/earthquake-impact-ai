/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // La página es solo del navegador: se construye como archivos, y así sirve en Docker, en Vercel y en AWS.
  output: 'export',
};

module.exports = nextConfig;
