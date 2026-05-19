const cards = [
  { label: 'Сотрудники', value: '0' },
  { label: 'Открытые заказ-наряды', value: '0' },
  { label: 'Работы в процессе', value: '0' },
  { label: 'Просрочено', value: '0' },
]

export default function App() {
  return (
    <main className="page">
      <section className="hero">
        <p className="eyebrow">Autoservice Admin</p>
        <h1>Контроль работ сотрудников автосервиса</h1>
        <p className="subtitle">
          Подготовленный стартовый интерфейс для будущей панели администратора.
        </p>
      </section>

      <section className="grid">
        {cards.map((card) => (
          <article key={card.label} className="card">
            <span>{card.label}</span>
            <strong>{card.value}</strong>
          </article>
        ))}
      </section>

      <section className="panel">
        <h2>Следующие шаги</h2>
        <ul>
          <li>Определить роли и права администратора/сотрудников</li>
          <li>Уточнить жизненный цикл заказ-наряда</li>
          <li>Добавить сущности сотрудников, работ и назначений</li>
          <li>Подключить БД и аутентификацию</li>
        </ul>
      </section>
    </main>
  )
}
