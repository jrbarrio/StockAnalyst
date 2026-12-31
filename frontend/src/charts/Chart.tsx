import {useEffect, useRef} from 'react';
import {BORDER, GRID, MUTED, TEXT, TOOLTIP} from '../theme';
import {currentLanguage} from '../language';
import {SPANISH} from './spanish';

type Properties = Record<string, unknown>;

/** With its texts already written: who keeps one has to make it again when the language changes. */
export interface Figure {
  title?: string;
  height: number;
  traces: Properties[];
  layout?: Record<string, unknown>;
}

const plotly = () => import('plotly.js-finance-dist-min'); // large: only the pages with charts load it

const AXIS = {
  gridcolor: GRID,
  zeroline: false,
  automargin: true,
  ticklabelstandoff: 6,
  tickfont: {color: MUTED, size: 12},
};
const X_AXIS = {...AXIS, showgrid: false};
const CONFIG = {
  displaylogo: false,
  responsive: true,
  modeBarButtonsToRemove: ['lasso2d', 'select2d'],
  locales: {es: SPANISH},
};
// Without them, Plotly writes B for thousands of millions, which in Spanish is another number.
const SPANISH_AXIS = {exponentformat: 'none', separatethousands: true};
const SPANISH_DATES = {hoverformat: '%d %b %Y'}; // by itself, Plotly would write 24 dic, 2026

/** A Plotly chart with its title above and its legend below, so that neither covers it on a phone. */
export function Chart({title, height, traces, layout = {}}: Figure) {
  const element = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let replaced = false;
    void plotly().then(({default: Plotly}) => {
      if (!replaced && element.current)
        void Plotly.react(element.current, traces, complete(layout, height), {...CONFIG, locale: currentLanguage()});
    });
    return () => {
      replaced = true;
    };
  }, [traces, layout, height]);
  useEffect(() => {
    const drawn = element.current!;
    return () =>
      void plotly().then(({default: Plotly}) => {
        if (!drawn.isConnected) Plotly.purge(drawn);
      });
  }, []);
  return (
    <figure className="chart">
      {title && <figcaption>{title}</figcaption>}
      <div ref={element} style={{height}} />
    </figure>
  );
}

function complete(layout: Properties, height: number) {
  const inSpanish = currentLanguage() === 'es';
  const y = inSpanish ? {...AXIS, ...SPANISH_AXIS} : AXIS;
  const axes = Object.fromEntries(
    Object.entries({xaxis: {}, yaxis: {}, ...layout}).map(([name, value]) => [
      name,
      name === 'xaxis'
        ? {
            ...X_AXIS,
            ...(inSpanish && (value as Properties).type === 'date' && SPANISH_DATES),
            ...(value as Properties),
          }
        : name.startsWith('yaxis')
          ? {...y, ...(value as Properties)}
          : value,
    ]),
  );
  return {
    height,
    autosize: true,
    margin: {l: 10, r: 10, t: 20, b: 10},
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: {family: 'Red Hat Text, sans-serif', color: TEXT, size: 12},
    legend: {orientation: 'h', yref: 'container', yanchor: 'bottom', y: 0, x: 0, font: {color: MUTED}},
    hoverlabel: {bgcolor: TOOLTIP, bordercolor: BORDER, font: {color: TEXT}},
    ...(inSpanish && {separators: ',.'}),
    ...axes,
  };
}

/** Charts one above the other that share the dates, from top to bottom: the layout of their axes, given the part of the
 * height of each. Their traces go to the axes y, y2, y3... */
export function stacked(heights: number[], gap: number, axes: Properties[] = []) {
  const available = 1 - gap * (heights.length - 1);
  let top = 1;
  const layout: Properties = {xaxis: {anchor: heights.length > 1 ? `y${heights.length}` : 'y', type: 'date'}};
  heights.forEach((part, index) => {
    const bottom = top - part * available;
    layout[index ? `yaxis${index + 1}` : 'yaxis'] = {domain: [Math.max(bottom, 0), top], ...axes[index]};
    top = bottom - gap;
  });
  return layout;
}

/** Text from outside in a chart, where Plotly would take it as HTML or as part of a template. */
export function plain(text: string) {
  return text.replace(/[&<>%{}]/g, character => `&#${character.charCodeAt(0)};`);
}
