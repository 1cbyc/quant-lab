import Link from 'next/link';
import { useRouter } from 'next/router';

const pages = [
  { href: '/', name: 'Backtest' },
  { href: '/findings', name: 'Findings' },
];

export default function PageHeader() {
  const { pathname } = useRouter();
  return (
    <header className="mx-auto flex max-w-5xl flex-wrap items-baseline gap-x-8 gap-y-2 px-4 pt-8 sm:px-8">
      <span className="font-semibold">Quant Lab</span>
      <nav aria-label="Pages" className="flex gap-6">
        {pages.map(({ href, name }) => (
          <Link
            key={href}
            href={href}
            aria-current={pathname === href ? 'page' : undefined}
            className="py-2 text-muted underline-offset-8 hover:text-ink aria-[current=page]:text-ink aria-[current=page]:underline"
          >
            {name}
          </Link>
        ))}
      </nav>
    </header>
  );
}
