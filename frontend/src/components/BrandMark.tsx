// Local copies of the marks published by each brand.
const logos = new Map([
  ["deepseek", "deepseek.png"], // www.deepseek.com/favicon.ico
  ["openai", "openai.svg"], // openai.com/favicon.svg
  ["meta-llama", "meta.svg"], // ai.meta.com favicon, static.xx.fbcdn.net/rsrc.php/yf/r/-7pQO6hUGK_.svg
  ["darkbloom", "darkbloom.svg"], // www.darkbloom.ai/favicon.svg
  ["deepinfra", "deepinfra.png"], // deepinfra.com/fav-64.png
  ["nanogpt", "nanogpt.png"], // nano-gpt.com/favicon/android-chrome-192x192.png
])

export function BrandMark({ brand }: { brand: string }) {
  const file = logos.get(brand.trim().toLowerCase())
  return file ? <img className="brand-mark" src={`/logos/${file}`} alt="" /> : null
}
