import ChatWidget from './ChatWidget'
import { site } from './site'

const year = new Date().getFullYear()

export default function App() {
  return (
    <>
      <header className="nav">
        <span className="brand">{site.name}</span>
      </header>

      <main>
        <section className="hero">
          <p className="eyebrow">{site.eyebrow}</p>
          <h1>{site.headline}</h1>
          <p>{site.intro}</p>
        </section>

        <ul className="section cards">
          {site.features.map((feature) => (
            <li key={feature.name} className="card">
              <h2>{feature.name}</h2>
              <p>{feature.text}</p>
            </li>
          ))}
        </ul>
      </main>

      <footer>
        © {year} {site.name}
      </footer>

      <ChatWidget />
    </>
  )
}
