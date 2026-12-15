// Sends one real chat from the website, reloads, and checks the history is still there.
import puppeteer from 'puppeteer-core'

const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', headless: true })
try {
  const page = await browser.newPage()
  await page.setViewport({ width: 1280, height: 800 })
  await page.goto('http://chatbot.localhost', { waitUntil: 'networkidle0' })
  await page.click('.chat-toggle')
  await page.waitForSelector('.chat-form input')
  await page.type('.chat-form input', 'What can you do?')
  await page.waitForSelector('.chat-form button:not([disabled])')
  const reply = page.waitForResponse((r) => r.url().endsWith('/api/chat'), { timeout: 180000 })
  await page.keyboard.press('Enter')
  const status = (await reply).status()
  if (status !== 200) throw new Error(`chat returned ${status}`)
  await page.reload({ waitUntil: 'networkidle0' })
  await page.click('.chat-toggle')
  await page.waitForFunction(() => document.querySelectorAll('.bubble').length === 3)
  if (process.argv[2]) await page.screenshot({ path: process.argv[2] })
} finally {
  await browser.close()
}
