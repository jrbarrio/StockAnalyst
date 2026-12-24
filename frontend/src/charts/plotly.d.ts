/** Only what Chart.tsx uses: the package has no types. */
declare module 'plotly.js-finance-dist-min' {
  type Properties = Record<string, unknown>;
  const Plotly: {
    react(element: HTMLElement, traces: Properties[], layout: Properties, config: Properties): Promise<unknown>;
    purge(element: HTMLElement): void;
  };
  export default Plotly;
}
