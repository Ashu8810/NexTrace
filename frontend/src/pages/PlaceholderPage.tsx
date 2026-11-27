import {
  ArrowLeft,
  Compass,
  Lightbulb,
  Network,
  Radar,
  Route,
  Wrench,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge, PageHeading } from '../components/Feedback'

const modules = {
  territory: {
    name: 'Territory Intelligence',
    icon: Compass,
    description:
      'A dedicated view of geographic coverage and industrial territories.',
  },
  leads: {
    name: 'Lead Discovery',
    icon: Radar,
    description:
      'A dedicated view for exploring evidence-backed prospective accounts.',
  },
  nextNeed: {
    name: 'Next-Need Intelligence',
    icon: Lightbulb,
    description:
      'A planned view of evidence-backed future product needs. Recommendations are not implemented in this phase.',
  },
  pathfinder: {
    name: 'Opportunity Pathfinder',
    icon: Network,
    description:
      'A dedicated workspace for objective-led opportunity discovery.',
  },
  trajectory: {
    name: 'Trajectory Intelligence',
    icon: Route,
    description: 'A dedicated view of account history and changes over time.',
  },
}

export function PlaceholderPage({ module }: { module: keyof typeof modules }) {
  const entry = modules[module]
  const Icon = entry.icon
  return (
    <>
      <PageHeading
        eyebrow="WORKSPACE / PLANNED MODULE"
        title={entry.name}
        description={entry.description}
      />
      <section className="panel placeholder-panel">
        <div className="placeholder-symbol">
          <Icon size={38} strokeWidth={1.2} />
        </div>
        <Badge tone="amber">PLANNED · NOT YET IMPLEMENTED</Badge>
        <h2>More intelligence, in a future phase.</h2>
        <p>
          This module has not been connected to the application yet. Account
          Intelligence is available now for searching companies and exploring
          their profiles.
        </p>
        <Link className="button secondary" to="/accounts">
          Explore Account Intelligence <ArrowLeft size={15} />
        </Link>
        <div className="placeholder-footnote">
          <Wrench size={14} />
          No analytics or recommendations are generated on this page.
        </div>
      </section>
    </>
  )
}

export function NotFoundPage() {
  return (
    <section className="panel placeholder-panel">
      <div className="eyebrow">404 / PAGE NOT FOUND</div>
      <h1>This view doesn’t exist.</h1>
      <p>Return to the workspace to continue exploring.</p>
      <Link className="button primary" to="/">
        Back to overview <ArrowLeft size={15} />
      </Link>
    </section>
  )
}
