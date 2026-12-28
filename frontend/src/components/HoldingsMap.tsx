import {useLayoutEffect, useRef, useState} from 'react';
import {treemap} from '../charts/treemap';
import {t} from '../texts';

const GAP = 4;

export interface Tile {
  symbol: string;
  name: string;
  size: number;
  change: string;
  value: string;
  color: string;
}

/** The holdings as tiles, with areas in proportion to their value (largest first). */
export function HoldingsMap({tiles, onOpen}: {tiles: Tile[]; onOpen: (symbol: string) => void}) {
  const map = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({width: 0, height: 0});
  const [, setFontReady] = useState(false);

  useLayoutEffect(() => {
    const measure = () => setSize({width: map.current!.clientWidth, height: map.current!.clientHeight});
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(map.current!);
    void document.fonts.ready.then(() => setFontReady(true)); // what fits depends on the font
    return () => observer.disconnect();
  }, []);
  useLayoutEffect(() => map.current!.querySelectorAll('button').forEach(fitLines));

  return (
    <div ref={map} className="holdings-map">
      {size.width > 0 &&
        treemap(tiles, size.width + GAP, size.height + GAP).map(({tile, x, y, width, height}) => {
          const summary = `${tile.symbol}: ${tile.name}, ${tile.change}, ${tile.value}`;
          return (
            <button
              key={tile.symbol}
              type="button"
              data-symbol={tile.symbol}
              title={summary}
              aria-label={t().map.open(summary)}
              className={width < 110 || height < 70 ? 'tiny' : width < 230 || height < 150 ? 'small' : ''}
              style={{
                left: x,
                top: y,
                width: Math.max(width - GAP, 1),
                height: Math.max(height - GAP, 1),
                background: tile.color,
              }}
              onClick={() => onOpen(tile.symbol)}
            >
              <span className="symbol">{tile.symbol}</span>
              <span className="name">{tile.name}</span>
              <span className="change">{tile.change}</span>
              <span className="value">{tile.value}</span>
            </button>
          );
        })}
    </div>
  );
}

/** Leave only the lines that fit whole, the most important first; without its symbol, a tile's figures mean nothing. */
function fitLines(tile: HTMLButtonElement) {
  const lines = ['symbol', 'change', 'name', 'value'].map(name => tile.querySelector<HTMLElement>(`.${name}`)!);
  lines.forEach(line => {
    line.hidden = true;
  });
  for (const line of lines) {
    line.hidden = false;
    // a line is as wide as the tile without its margins, which the tile's own scrollWidth doesn't discount
    if (tile.scrollHeight > tile.clientHeight || line.scrollWidth > line.clientWidth) line.hidden = true;
    if (lines[0]!.hidden) return;
  }
}
