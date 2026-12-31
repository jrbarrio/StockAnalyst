/** The texts in Spanish, with the glossary of docs/changes/10-multi-language/plan.md. The customer is addressed as "tú".
 * What Yahoo gives, such as names, headlines and the lines of the statements, stays in English. */
import type {Texts} from '.';
import {day, number, percent, percentage, plain, signedPercent} from '../format';
import type {Values} from './reasons';

const plural = (count: number, one: string, many: string) => (count === 1 ? one : many);
const andList = (items: readonly (string | number)[]) =>
  items.length > 1 ? `${items.slice(0, -1).join(', ')} y ${items.at(-1)}` : items.join('');

const DIVIDENDS_COLLECTED =
  'Dividendos en efectivo desde tu primera compra, brutos (antes de la retención de impuestos)';
const XIRR =
  'Rentabilidad ponderada por capital (TIR): las compras y las ventas cuentan como dinero que entra y sale en sus ' +
  'fechas, así que no son crecimiento; los dividendos en efectivo cuentan como dinero recibido.';
const ON_INVESTED =
  'Ganancia (valor más dividendos en efectivo menos inversión neta) respecto a la inversión neta (compras menos ventas).';

const oversold = (v: Values) => `vendes ${plain(v.sold)} ${v.symbol} el ${v.date}, pero solo tienes ${plain(v.held)}`;
const found = (values: Values['found']) =>
  andList(values.map(({text, row, sheet}) => `"${text}" en la fila ${row}${sheet ? ` de ${sheet}` : ''}`));
const inSheet = (sheet: string | null | undefined) => (sheet ? `La hoja ${sheet}` : 'El archivo');
const utc = (instant: string) => `las ${instant.slice(11, 16)} UTC del ${day(instant)}`;
const FIELDS: Record<string, string> = {
  symbol: 'ticker',
  type: 'tipo',
  date: 'fecha',
  shares: 'acciones',
  price: 'precio',
  file: 'archivo',
  language: 'idioma',
};

/** The names that the exported files have (stockanalyst/adapters/files/names.py), for those that a file lacks. */
export const FILE_COLUMNS: Record<string, string> = {
  date: 'Fecha',
  ex_date: 'Fecha ex-dividendo',
  ticker: 'Ticker',
  type: 'Tipo',
  shares: 'Acciones',
  price: 'Precio',
  currency: 'Divisa',
  amount: 'Importe',
  received_as: 'Recibido en',
};
export const FILE_SHEETS: Record<string, string> = {transactions: 'Operaciones', dividends: 'Dividendos'};
const namesOf = (names: Record<string, string>, keys: string[]) => keys.map(key => names[key] ?? key).join(', ');

export const es: Texts = {
  // --- What several pages use -------------------------------------------------------
  pages: {portfolio: 'Mi cartera', tickers: 'Mis tickers', alerts: 'Alertas', profile: 'Mi perfil'},
  common: {
    cancel: 'Cancelar',
    close: 'Cerrar',
    help: 'Ayuda',
    loading: 'Cargando…',
    loadingTicker: symbol => `Cargando ${symbol}…`,
    notAvailable: 'No disponible.',
    open: 'Abrir',
    period: 'Periodo',
    reload: 'Recargar',
    show: 'Mostrar',
    stop: 'Parar',
    table: 'Tabla',
    tryAgain: 'Reintentar',
  },
  words: {
    amount: 'Importe',
    amountIn: currency => `Importe (${currency})`,
    date: 'Fecha',
    dividendYield: 'Rentabilidad por dividendo',
    dividendsCollected: 'Dividendos cobrados',
    exDividendDate: 'Fecha ex-dividendo',
    gain: 'Ganancia',
    netInvested: 'Inversión neta',
    perShare: 'Por acción',
    price: 'Precio',
    pricePerShare: 'Precio por acción',
    receivedAs: 'Recibido en',
    shares: 'Acciones',
    ticker: 'Ticker',
    type: 'Tipo',
    value: 'Valor',
    volume: 'Volumen',
  },
  periods: {
    '1mo': '1M',
    '3mo': '3M',
    '6mo': '6M',
    ytd: 'Este año',
    '1y': '1A',
    '2y': '2A',
    '5y': '5A',
    '10y': '10A',
    max: 'Máx.',
  },
  ranges: {'1y': '1A', '2y': '2A', '5y': '5A', '10y': '10A', '20y': '20A', max: 'Máx.'},
  transactionTypes: {buy: 'Compra', company_equity: 'Plan de acciones', scrip: 'Scrip dividend', sell: 'Venta'},
  dividendKinds: {cash: 'Efectivo', scrip: 'Scrip (acciones)'},
  statements: {income_stmt: 'Cuenta de resultados', balance_sheet: 'Balance', cashflow: 'Flujo de caja'},
  errors: {
    drawing: 'Algo ha ido mal. Recarga la página para volver a intentarlo.',
    unexpected: 'Algo ha ido mal.',
    unreachable: 'La aplicación no responde. Comprueba que está en marcha y vuelve a intentarlo.',
    nothingToExport: 'No hay operaciones que exportar.',
    anotherAccount: 'Otra cuenta ha iniciado sesión en StockAnalyst en este navegador.',
  },

  // --- Around the pages ---------------------------------------------------------------
  reasons: {
    unknown_type: v => `Tipo de operación desconocido: "${v.written}".`,
    only_purchases_are_company_equity: () => 'Solo las compras pueden ser de un plan de acciones.',
    scrip_is_received: () =>
      'Un scrip dividend son acciones recibidas, no una venta ni una compra de un plan de acciones.',
    shares_missing: () => 'Indica cuántas acciones (más de 0).',
    date_in_the_future: () => 'La fecha no puede ser futura.',
    date_too_early: v => `La fecha no puede ser anterior al ${day(v.date)}.`,
    price_negative: () => 'El precio no puede ser negativo.',
    number_too_large: v => `Las acciones y los precios no pueden pasar de ${number(v.most, 0)}.`,
    identity_incomplete: () => 'Google no ha dado ningún correo.',
    symbol_missing: () => 'Falta el símbolo del ticker.',
    price_missing: v => `No hay precio de ${v.symbol} el ${v.date} ni antes; indica el precio que pagaste.`,
    price_missing_in_file: v => `No hay precio de ${v.symbol} el ${v.date} ni antes; escribe el precio que pagaste.`,
    split_always_counts: () => 'Un split que quita acciones siempre cuenta.',
    unknown_dividend_kind: v => `Tipo de dividendo desconocido: "${v.written}".`,
    not_followed: v => `${v.symbol} no es uno de tus tickers.`,
    nothing_to_export: () => 'No hay operaciones que exportar.',
    wrong_currency: v => `${v.symbol} cotiza en ${v.currency}, no en "${v.written}".`,
    digits_lost: v => `"${v.written}" ha perdido cifras: escribe el número entero.`,
    not_a_number: v => `"${v.written}" no es un número.`,
    number_in_two_ways: v =>
      `"${v.written}" se puede leer de dos formas: escribe ${v.with_decimals} si tiene decimales, o ` +
      `${v.without_decimals} si no los tiene.`,
    number_out_of_range: v => `"${v.written}" está fuera de los límites.`,
    not_a_date: v => `"${v.written}" no es una fecha como 2021-02-15.`,
    date_in_two_ways: v => `"${v.written}" se puede leer de dos formas: escribe ${v.dates.join(' o ')}.`,
    date_is_a_number: v => `La fecha es el número ${v.written}: da a la celda formato de fecha.`,
    date_missing: () => 'Falta la fecha.',
    type_missing: () => 'Falta el tipo.',
    not_a_type: v =>
      `"${v.written}" no es un tipo: usa Compra, Plan de acciones, Scrip dividend, Venta, Dividendo en efectivo o ` +
      'Dividendo en acciones.',
    received_as_missing: () => 'Falta cómo se recibió el dividendo.',
    not_received_as: v => `"${v.written}" no es una forma de recibir un dividendo: usa Efectivo o Acciones.`,
    ticker_missing: () => 'Falta el ticker.',
    not_a_ticker: v => `"${v.written}" no es un ticker.`,
    currency_missing: () => 'Falta la divisa.',
    amount_without_price: () => 'Hay importe, pero no precio.',
    amount_missing: () => 'Falta el importe: escribe acciones × precio.',
    amount_wrong: v =>
      `El importe ${plain(v.amount)} no es ${plain(v.shares)} acciones × ${plain(v.price)}: corrige el que esté mal.`,
    dividend_with_figures: () => 'Un dividendo en efectivo o en acciones solo tiene fecha y ticker.',
    without_transactions: v => `No hay operaciones de ${v.symbol}, ni en el archivo ni registradas.`,
    opposite_dividend: v => `La fila ${v.row}${v.sheet ? ` de ${v.sheet}` : ''} dice lo contrario de este dividendo.`,
    file_too_large: v =>
      `El archivo ocupa más de ${v.most} MB. Divídelo en varios e importa primero las filas más antiguas.`,
    file_damaged: () =>
      'El archivo está dañado o es de otro tipo. Vuelve a guardarlo como CSV o Excel (.xlsx) y elige el nuevo.',
    file_without_rows: () => 'El archivo no tiene operaciones. Elige otro.',
    file_with_too_many_columns: v =>
      `El archivo tiene más de ${number(v.most, 0)} columnas. Elimina las que hayas añadido e inténtalo de nuevo.`,
    file_with_too_many_rows: v =>
      `El archivo tiene más de ${number(v.most, 0)} operaciones. Divídelo en varios e importa primero las filas más ` +
      'antiguas.',
    file_with_too_many_tickers: v =>
      `El archivo tiene ${v.count} tickers cuyos datos hay que descargar, y como máximo pueden ser ${v.most} a la vez. ` +
      'Divídelo en varios e importa primero las filas más antiguas.',
    excel_too_large: () =>
      'El archivo de Excel es demasiado grande por dentro. Divídelo en varios e importa primero las filas más antiguas.',
    excel_too_old: () =>
      'Es un archivo de Excel antiguo (.xls) o tiene contraseña. Guárdalo como .xlsx sin contraseña y elige el nuevo.',
    pdf_not_imported: () => 'Un PDF no se puede importar. Exporta la cartera como CSV o Excel y elige ese archivo.',
    columns_missing: v =>
      `${v.sheet ? `En la hoja ${v.sheet}` : 'En el archivo'} faltan estas columnas: ${namesOf(FILE_COLUMNS, v.columns)}. Solo se ` +
      'pueden importar archivos con las columnas de la exportación.',
    columns_repeated: v =>
      `${inSheet(v.sheet)} tiene más de una columna llamada ${v.columns.join(', ')}. Deja solo una.`,
    sheet_missing: v =>
      `El archivo no tiene ninguna hoja llamada ${namesOf(FILE_SHEETS, [v.sheet!])}. Solo se pueden importar archivos de Excel con las hojas de ` +
      'la exportación: Operaciones y Dividendos, aunque una esté vacía.',
    sheets_repeated: v =>
      `El archivo tiene más de una hoja con los mismos datos: ${v.sheets.join(', ')}. Deja solo una.`,
    numbers_mixed: v =>
      `El archivo mezcla números con coma decimal y con punto decimal: ${found(v.found)}. Escríbelos todos igual.`,
    dates_mixed: v =>
      `El archivo mezcla fechas con el día primero y con el mes primero: ${found(v.found)}. Escríbelas todas igual.`,
    not_signed_in: () => 'Inicia sesión para continuar.',
    customer_changed: () =>
      'Otra cuenta ha iniciado sesión en StockAnalyst en este navegador. No se ha hecho nada; recarga la página para ' +
      'seguir con esa cuenta.',
    wrong_address: v => `Abre la aplicación en ${v.detail}.`,
    foreign_request: () => 'Solo se aceptan cambios desde la propia aplicación.',
    not_found: () => 'No hay nada en esta dirección.',
    not_accepted: v => `${v.detail}.`,
    wrong_fields: v => `Revisa estos valores: ${v.fields.map(field => FIELDS[field] ?? field).join(', ')}.`,
    ticker_not_found: v => `No se han encontrado datos de "${v.symbol}". Comprueba el símbolo en finance.yahoo.com.`,
    ticker_not_loaded: v =>
      `${v.symbol} todavía no se ha cargado en la base de datos; ejecuta: uv run python update_db.py ${v.symbol}.`,
    transaction_not_found: () => 'Esta operación ya no está registrada, así que no se ha cambiado nada.',
    transactions_changed: v =>
      `No se ha eliminado nada: ${v.symbol} tiene ahora ${v.count} ` +
      `${plural(v.count, 'operación registrada', 'operaciones registradas')}. Compruébalo y vuelve a intentarlo.`,
    split_not_found: () => 'Este split ya no afecta a tus acciones, así que no se ha cambiado nada.',
    question_changed: () => 'Tus operaciones han cambiado, así que no se ha hecho nada.',
    oversold: v => `No tienes tantas acciones: ${oversold(v)}.`,
    cannot_delete: v => `No se puede eliminar: una venta posterior necesita estas acciones (${oversold(v)}).`,
    cannot_change_type: v => `No se puede cambiar el tipo: no habría acciones suficientes (${oversold(v)}).`,
    cannot_choose_split: v =>
      `No se puede cambiar si el split cuenta: no habría acciones suficientes (${oversold(v)}).`,
    exchange_rate_not_loaded: v =>
      `No se puede valorar tu cartera porque falta el tipo de cambio ${v.symbol}. Cárgalo con ` +
      `\`make load TICKERS="${v.symbol}"\` y recarga la página.`,
    import_changed: () => 'Tu cartera ha cambiado desde que se comprobó el archivo, así que no se ha importado nada.',
    files_busy: () =>
      'La aplicación está ocupada con otros archivos, así que no se ha hecho nada con el tuyo. Vuelve a intentarlo en ' +
      'un momento.',
    changes_busy: () =>
      'Todavía se están haciendo otros cambios tuyos, así que este no se ha hecho. Vuelve a intentarlo en un momento.',
    yahoo_limit: v =>
      `Yahoo Finance no acepta más peticiones por ahora, así que no se ha podido descargar ${v.symbol}. Espera unos ` +
      'minutos y vuelve a intentarlo.',
    yahoo_refused: v =>
      `Yahoo Finance se ha negado a dar los datos de ${v.symbol}. Vuelve a intentarlo; si sigue pasando, hay que ` +
      'actualizar la aplicación: los detalles están en su registro.',
    yahoo_no_answer: v =>
      `Yahoo Finance no ha dado ninguna respuesta útil sobre ${v.symbol}. Vuelve a intentarlo en un momento.`,
    yahoo_incomplete: v =>
      `Yahoo Finance no ha dicho en qué divisa cotiza ${v.symbol}, así que no se ha guardado nada. Vuelve a intentarlo ` +
      'en un momento.',
    copilot_not_configured: () =>
      'Copilot no está configurado: necesita una clave válida de OpenRouter. Ponla en `.env` como `OPENROUTER_API_KEY` ' +
      'y reinicia la aplicación.',
    copilot_limit: () =>
      'Copilot ha llegado al límite de peticiones de su clave de OpenRouter. Vuelve a intentarlo más tarde.',
    copilot_limit_until: v =>
      'Copilot ha llegado al límite de peticiones de su clave de OpenRouter. Vuelve a intentarlo después de ' +
      `${utc(v.until)}.`,
    copilot_spent: () =>
      'Copilot se ha quedado sin saldo o ha llegado al límite de gasto de su clave de OpenRouter. Añade saldo o sube el ' +
      'límite en OpenRouter.',
    copilot_spent_until: v =>
      'Copilot se ha quedado sin saldo o ha llegado al límite de gasto de su clave de OpenRouter. Vuelve a intentarlo ' +
      `después de ${utc(v.until)}.`,
    copilot_too_long: () =>
      'Esto es demasiado largo para el modelo de IA o para los límites de su clave. Pide algo más sencillo, o por partes.',
    copilot_too_expensive: () =>
      'Esto cuesta más de lo que el saldo de OpenRouter permite en una petición. Pide algo más sencillo, o por partes, o ' +
      'añade saldo en OpenRouter.',
    copilot_model: () =>
      'No se puede usar el modelo de IA. Revisa `OPENROUTER_MODEL` en `.env`: el modelo tiene que existir y admitir ' +
      'herramientas. Después, reinicia la aplicación.',
    copilot_not_allowed: () =>
      'La clave de OpenRouter no puede hacer esto: le falta un permiso, o uno de sus filtros ha bloqueado la pregunta. ' +
      'Revisa la clave en OpenRouter, o pregunta de otra forma.',
    copilot_refused: () => 'El modelo de IA, u OpenRouter, ha rechazado esta pregunta. Hazla de otra forma.',
    copilot_no_provider: () =>
      'Ahora ningún proveedor puede responder con el modelo de IA. Vuelve a intentarlo en un momento. Si sigue pasando, ' +
      'revisa `OPENROUTER_MODEL` en `.env`: el modelo tiene que admitir herramientas.',
    copilot_unavailable: () =>
      'Los modelos de IA están ocupados o no han dado ninguna respuesta útil. Vuelve a intentarlo en un momento.',
    storage_unavailable: v =>
      `No se ha podido conectar con la base de datos. Arráncala con \`make db-up\`.\n\n${v.detail}`,
    internal: () => 'Algo ha ido mal. Los detalles están en el registro de la aplicación.',
  },
  layout: {
    navigation: 'Páginas',
    openMenu: 'Abrir el menú',
    closeMenu: 'Cerrar el menú',
    signedInAs: name => `Sesión iniciada como ${name}`,
    logOut: 'Cerrar sesión',
    account: 'Cuenta',
    accountOf: name => `Cuenta: ${name}`,
    stillSignedIn: 'Tu sesión sigue abierta.',
    languageNotChanged: 'No se ha cambiado el idioma.',
  },
  language: 'Idioma',
  signIn: {
    introduction:
      'Inicia sesión para tener tu propia lista de acciones y consultar sus precios, cuentas, dividendos y noticias.',
    where: 'El botón para iniciar sesión está arriba a la derecha.',
    withGoogle: 'Iniciar sesión con Google',
    withAnother: 'Iniciar sesión con otra cuenta',
    notConfigured:
      'El inicio de sesión con Google todavía no está configurado. Rellena el id y el secreto de cliente, y el secreto ' +
      'de las cookies, en `secrets.toml` (mira `secrets.toml.example`) y reinicia la aplicación.',
    rejected: {
      no_email: 'Tu cuenta de Google no ha compartido un correo, y StockAnalyst lo necesita. Prueba con otra cuenta.',
      no_database:
        'No se ha podido conectar con la base de datos. Arráncala con `make db-up` y vuelve a iniciar sesión. El motivo ' +
        'está en el registro de la aplicación.',
      failed: 'El inicio de sesión con Google no ha terminado. Vuelve a intentarlo.',
    },
  },
  profile: {
    name: 'Nombre',
    email: 'Correo',
    memberSince: 'Miembro desde',
    signedIn: 'Último inicio de sesión',
    fromGoogle: 'Has iniciado sesión con tu cuenta de Google. Tu nombre y tu correo vienen de Google.',
  },

  // --- Dividend value criteria --------------------------------------------------------
  verdicts: {
    all_met: 'Cumple todos los criterios',
    timing_pending: 'Fundamentales cumplidos, faltan señales de entrada',
    not_met: 'Fundamentales no cumplidos',
  },
  criteria: {
    yield: {
      name: () => 'Rentabilidad por encima de su media de 5 años',
      detail: v =>
        `Rentabilidad del ${percentage(v.yield_pct)} frente a una media de 5 años del ${percentage(v.average_yield_pct)}`,
      unknown: 'Rentabilidad o media de 5 años no disponible',
    },
    payout: {
      name: v => `Payout por debajo del ${percent(v.most, 0)}`,
      detail: v => `Payout del ${percent(v.payout_ratio, 0)}`,
      unknown: 'Payout no disponible',
    },
    dividends: {
      name: () => 'Dividendos todos los años durante 5 años, sin recortes',
      detail: v =>
        v.years_without.length
          ? `Sin dividendos en ${andList(v.years_without)}`
          : v.years_with_a_cut.length
            ? `Recorte del dividendo en ${andList(v.years_with_a_cut)}`
            : `Pagado cada año de ${v.first_year} a ${v.last_year}, sin recortes`,
      unknown: '',
    },
    pe: {
      name: v => `PER por debajo de ${v.most}`,
      detail: v => `PER de los últimos 12 meses: ${number(v.trailing_pe, 1)}`,
      unknown: 'PER no disponible (sin beneficios o sin datos)',
    },
    rsi: {
      name: () => 'RSI recuperándose de la sobreventa',
      detail: v => `RSI ${number(v.rsi, 1)}, mínimo de ${number(v.lowest_rsi, 1)} en las últimas ${v.days} sesiones`,
      unknown: 'No hay suficiente historial de precios',
    },
    bollinger: {
      name: () => 'Precio cerca o por debajo de la banda inferior de Bollinger',
      detail: v => `Precio ${number(v.price)}, bandas ${number(v.lower_band)} – ${number(v.upper_band)}`,
      unknown: 'No hay suficiente historial de precios',
    },
    sma200: {
      name: () => 'Retroceso hacia una SMA 200 creciente',
      detail: v =>
        `SMA 200 ${number(v.sma200)}, ${v.rising ? 'subiendo' : 'bajando'} en ${v.days} días; ` +
        `el precio está a ${signedPercent(v.from_sma200, 1)} de ella`,
      unknown: 'No hay suficiente historial de precios',
    },
    ema: {
      name: () => 'EMA 12 por encima de la EMA 26 (rebote confirmado)',
      detail: v =>
        (v.above ? 'Por encima' : 'Por debajo') +
        (v.crossed_days_ago === null
          ? ''
          : ` desde que se cruzaron hace ${v.crossed_days_ago} ${plural(v.crossed_days_ago, 'sesión', 'sesiones')}`),
      unknown: 'No hay suficiente historial de precios',
    },
  },
  screen: {
    title: 'Criterios de valor por dividendo:',
    counts: (fundamentals, timing) => `(${fundamentals} fundamentales, ${timing} señales de entrada)`,
    fundamentals: 'Fundamentales (hacen falta todos)',
    timing: least => `Señales de entrada (al menos ${least})`,
    notAdvice:
      'Una comprobación mecánica de tus criterios para acciones infravaloradas con dividendos continuos, no un consejo ' +
      'de inversión.',
  },
  alerts: {
    introduction:
      'Tus tickers, los que tienes y los que están en observación, colocados según los criterios de entrada que cumplen: ' +
      'los mejores están arriba a la derecha. Una comprobación mecánica de tus criterios, no un consejo de inversión.',
    checking: 'Comprobando tus tickers…',
    none: 'Todavía no hay tickers que comprobar. Añade alguno a tu lista de observación en Mis tickers.',
    allMet: 'Cumplen todos los criterios',
    entrySignal: 'Señal de compra',
    entrySignalHelp: least => `Al menos ${least} señales de entrada cumplidas, sean cuales sean los fundamentales`,
    checked: 'Tickers comprobados',
    fundamentalsMet: 'Fundamentales cumplidos',
    timingMet: 'Señales de entrada cumplidas',
    tickerInGrid: (symbol, name, timing, fundamentals, entry) =>
      `${symbol}: ${name}, cumple ${timing} ${plural(timing, 'señal', 'señales')} de entrada y ${fundamentals} ` +
      `${plural(fundamentals, 'fundamental', 'fundamentales')}${entry ? ', señal de compra' : ''}`,
    ranking: 'Clasificación',
    owned: 'en cartera',
    selected: 'seleccionado',
    counts: (timing, fundamentals) => `${timing} señales, ${fundamentals} fundamentales`,
    order: least =>
      'Primero los que cumplen todos los criterios, después por señales de entrada y después por fundamentales. Los ' +
      `tickers con marco tienen una señal de compra: al menos ${least} señales de entrada, sean cuales sean los ` +
      'fundamentales.',
  },

  // --- Tickers ------------------------------------------------------------------------
  tickers: {
    welcome: 'Te damos la bienvenida a StockAnalyst',
    none:
      'Todavía no sigues ningún ticker. Añade uno para observarlo en la barra lateral, o registra las acciones que ' +
      'tienes en la pestaña Operaciones de Mi cartera.',
    owned: count => `Mis tickers (${count})`,
    noneOwned: 'Todavía no tienes acciones.',
    record: 'Registrar compras y ventas',
    observation: count => `En observación (${count})`,
    stopFollowing: symbol => `Dejar de seguir ${symbol}`,
    alsoDelete: (symbol, count) =>
      `¿Dejar de seguir ${symbol} y eliminar ${plural(count, 'su operación', `sus ${count} operaciones`)}? No se puede ` +
      'deshacer.',
    delete: symbol => `Eliminar ${symbol}`,
    add: 'Añadir un ticker',
    addHelp: 'Las acciones de la bolsa de Madrid acaban en .MC, p. ej. TEF.MC. Las criptomonedas son como BTC-EUR.',
    addExample: 'Un símbolo de Yahoo Finance, p. ej. AAPL',
    addToObservation: 'Añadir a observación',
    notFound: symbol => `No se han encontrado datos de "${symbol}".`,
    source: 'Datos de Yahoo Finance a través de yfinance, guardados en Postgres. Actualízalos con `make load`.',
    loadedAt: (symbol, when) => `Datos de ${symbol} cargados: ${when}`,
    latestPrice: (symbol, day) => `Último precio de ${symbol}: ${day}`,
    pricesAsOf: day => `Precios a ${day}`,
    tabs: {
      chart: 'Gráfico',
      technical: 'Técnico',
      profile: 'Perfil',
      financials: 'Cuentas',
      dividends: 'Dividendos',
      analysts: 'Analistas',
      holders: 'Accionistas',
      news: 'Noticias',
    },
    noNews: 'No hay noticias recientes.',
  },
  charts: {millions: 'Millones'},
  figures: {
    yearLow: 'Mínimo de 52 semanas',
    yearHigh: 'Máximo de 52 semanas',
    averageVolume: 'Volumen medio',
    marketCap: 'Capitalización',
    trailingPe: 'PER (últimos 12 meses)',
    forwardPe: 'PER (estimado)',
    trailingEps: 'BPA (últimos 12 meses)',
    priceToBook: 'Precio/valor contable',
    beta: 'Beta',
  },
  glance: {
    title: 'De un vistazo',
    timing: 'Señales de entrada',
    fundamentals: 'Fundamentales',
    met: (met, all) => `${met} de ${all}`,
    target: 'Objetivo técnico a 12 meses',
    youHold: 'Tienes',
    noShares: 'Ninguna acción',
    shares: shares => `${shares} acciones`,
    notAdvice:
      'Una comprobación mecánica de tus criterios y una lectura de los precios pasados, no un consejo de inversión.',
  },
  prices: {
    chart: 'Gráfico',
    styles: {candles: 'Velas', line: 'Línea'},
    averages: 'Medias móviles',
    none: 'No hay historial de precios de este periodo.',
    return: 'Rentabilidad del periodo',
    lastClose: 'Último cierre',
    table: 'Tabla de precios',
    open: 'Apertura',
    high: 'Máximo',
    low: 'Mínimo',
    close: 'Cierre',
    adjustedClose: 'Cierre aj.',
  },
  technical: {
    keyRisk: 'Riesgo principal:',
    catalyst: 'Catalizador:',
    asOf: day =>
      `Indicadores sobre los cierres diarios hasta el ${day}, calculados con TA-Lib. Una lectura de los precios pasados, ` +
      'no un consejo de inversión.',
    none: 'No hay historial de precios que analizar.',
    trend: 'Tendencia',
    trends: {bullish: 'Alcista', bearish: 'Bajista', mixed: 'Mixta'},
    rsiZones: {overbought: 'Sobrecompra', oversold: 'Sobreventa', neutral: 'Neutral'},
    adxStrengths: {strong: 'Tendencia fuerte', developing: 'Tendencia en desarrollo', weak: 'Tendencia débil'},
    bandPositions: {
      above: 'Por encima de la banda superior',
      upper_region: 'Zona de la banda superior',
      middle_region: 'Zona de la banda media',
      lower_region: 'Zona de la banda inferior',
      below: 'Por debajo de la banda inferior',
    },
    unknownBands: 'No disponible',
    summary: {
      averages: (price, sma50, sma200) => `${price} frente a SMA 50 ${sma50} y SMA 200 ${sma200}`,
      trend: {
        bullish: price => `La tendencia es alcista: el precio (${price}) está por encima de las dos medias móviles.`,
        bearish: price => `La tendencia es bajista: el precio (${price}) está por debajo de sus medias móviles.`,
        mixed: price => `La tendencia es mixta: el precio (${price}) está entre sus medias móviles.`,
      },
      adx: {
        strong: adx => `El ADX (${adx}) indica una tendencia fuerte: la dirección actual está bien establecida.`,
        developing: adx => `El ADX (${adx}) indica una tendencia en desarrollo.`,
        weak: adx => `El ADX (${adx}) indica una tendencia débil.`,
      },
      rsi: {
        overbought: rsi => `El RSI (${rsi}) está en sobrecompra: la subida puede ser excesiva y es habitual una pausa.`,
        oversold: rsi =>
          `El RSI (${rsi}) está en sobreventa: las ventas pueden estar agotándose y es habitual un rebote.`,
        neutral: rsi => `El RSI (${rsi}) es neutral.`,
      },
      momentum: (positive, days) =>
        `El impulso a corto plazo es ${positive ? 'positivo' : 'negativo'}: la EMA 12 está por ` +
        `${positive ? 'encima' : 'debajo'} de la EMA 26` +
        (days === null ? '.' : ` desde que se cruzaron hace ${days} ${plural(days, 'sesión', 'sesiones')}.`),
      bands: {
        above: 'El precio está por encima de la banda superior de Bollinger.',
        upper_region: 'El precio está en la zona superior de las bandas de Bollinger.',
        middle_region: 'El precio está en la zona media de las bandas de Bollinger.',
        lower_region: 'El precio está en la zona inferior de las bandas de Bollinger.',
        below: 'El precio está por debajo de la banda inferior de Bollinger.',
      },
      risk: (gain, volatility, drawdown) =>
        `En el último año ha rentado un ${gain}, con una volatilidad anualizada del ${volatility} y una caída máxima ` +
        `del ${drawdown}.`,
    },
    risks: {
      death_cross: days =>
        `Cruce de la muerte hace ${days} ${plural(days, 'sesión', 'sesiones')} (SMA 50 por debajo de la SMA 200): la ` +
        'tendencia a largo plazo se ha vuelto bajista.',
      below_averages: () =>
        'El precio está por debajo de sus medias móviles; la tendencia bajista todavía no ha cambiado.',
      overbought: () => 'El RSI está en sobrecompra: es posible un retroceso hacia las medias móviles.',
      without_direction: () =>
        'El ADX es débil: el precio no tiene una dirección clara y las señales son menos fiables.',
    },
    catalysts: {
      golden_cross_ahead: () =>
        'Que la SMA 50 vuelva a superar la SMA 200 (un cruce dorado) indicaría que la tendencia a largo plazo se vuelve ' +
        'alcista.',
      above_sma50: sma50 =>
        `Un cierre por encima de la SMA 50 (${sma50}) sería la primera señal de que la tendencia mejora.`,
      golden_cross: (_, days) =>
        `El cruce dorado de hace ${days} ${plural(days, 'sesión', 'sesiones')} apoya la tendencia alcista mientras el ` +
        'precio siga por encima de la SMA 50.',
    },
    trendHelp: (price, sma50, sma200) =>
      `Precio ${price} frente a la SMA 50 (${sma50}) y la SMA 200 (${sma200}). Alcista: por encima de las dos; bajista: ` +
      'por debajo de ellas; mixta: entre las dos.',
    rsiHelp: 'Índice de fuerza relativa: por encima de 70, sobrecompra; por debajo de 30, sobreventa.',
    adxHelp:
      'Índice direccional medio, la fuerza de la tendencia sea cual sea su dirección: 25 o más es una tendencia fuerte, ' +
      'y menos de 20 una débil.',
    crossed: days => `Se cruzaron hace ${days} ${plural(days, 'sesión', 'sesiones')}`,
    emaHelp: 'Impulso a corto plazo: alcista mientras la EMA de 12 días esté por encima de la de 26 días.',
    bandsHelp: (lower, upper, middle) => `Bandas ${lower} – ${upper}, media ${middle}.`,
    target: 'Objetivo técnico (12M)',
    targetHelp: (low, high) =>
      `Rango de 1 año: ${low} – ${high}. Con tendencia alcista, el máximo de 1 año; si no, el retroceso de Fibonacci del ` +
      '50 % de ese rango.',
    risk: 'Riesgo (últimos 12 meses)',
    return: 'Rentabilidad',
    volatility: 'Volatilidad',
    volatilityHelp: 'Desviación típica anualizada de las rentabilidades diarias',
    sharpe: 'Ratio de Sharpe',
    sharpeHelp: 'Rentabilidad / volatilidad (tipo sin riesgo 0)',
    sortino: 'Ratio de Sortino',
    sortinoHelp: 'Rentabilidad / volatilidad anualizada solo de los días de bajada',
    maxDrawdown: 'Caída máxima',
    maxDrawdownHelp: 'La mayor caída desde un máximo anterior',
    averageDrawdown: 'Duración media de las caídas',
    days: days => `${days} días`,
    averageDrawdownHelp: 'Duración media de los periodos por debajo de un máximo anterior, en sesiones',
    upperBand: 'Bollinger superior',
    lowerBand: 'Bollinger inferior',
  },
  company: {
    summary: 'Resumen del negocio',
    noSummary: 'No hay resumen disponible.',
    title: 'Empresa',
    sector: 'Sector',
    industry: 'Industria',
    country: 'País',
    city: 'Ciudad',
    employees: 'Empleados',
    statistics: 'Estadísticas principales',
    valuation: 'Valoración',
    enterpriseValue: 'Valor de empresa (EV)',
    evToEbitda: 'EV/EBITDA',
    evToRevenue: 'EV/ingresos',
    priceToSales: 'Precio/ventas',
    peg: 'Ratio PEG',
    profitability: 'Rentabilidad',
    profitMargin: 'Margen neto',
    operatingMargin: 'Margen operativo',
    returnOnAssets: 'Rentabilidad sobre activos (ROA)',
    returnOnEquity: 'Rentabilidad sobre fondos propios (ROE)',
    revenueGrowth: 'Crecimiento de los ingresos',
    balance: 'Balance',
    totalCash: 'Efectivo total',
    totalDebt: 'Deuda total',
    debtToEquity: 'Deuda/fondos propios',
    currentRatio: 'Ratio de liquidez',
    freeCashFlow: 'Flujo de caja libre',
  },
  financials: {
    statement: 'Estado financiero',
    frequency: 'Frecuencia',
    frequencies: {annual: 'Anual', quarterly: 'Trimestral'},
    none: 'No hay datos de este estado financiero.',
  },
  tickerDividends: {
    none: 'No hay historial de dividendos.',
    splits: 'Splits',
    ratio: 'Proporción',
    noSplits: 'No hay splits registrados.',
    last: 'Último dividendo',
    annualRate: 'Dividendo anual',
    averageYield: 'Rentabilidad media de 5 años',
    payout: 'Payout',
    all: 'Todos los pagos de dividendos',
    dividend: 'Dividendo',
    range: 'Rango',
    noneIn: years => `Sin dividendos en ${plural(years, 'el último año', `los últimos ${years} años`)}.`,
    payments: range => `Dividendos por acción, cada pago por su fecha ex-dividendo (${range})`,
    perYear: 'Dividendos por acción y año (en gris, lo que va del año actual)',
    next: 'Próximo dividendo',
    nextEstimated: 'Próximo dividendo (estimado)',
    nextExDate: 'Próxima fecha ex-dividendo',
    nextExDateHelp: note => `${note} Compra antes de esta fecha para tener derecho al dividendo.`,
    paymentDate: 'Fecha de pago',
    notAnnounced: 'Todavía no anunciada.',
    noneExpected: 'No se espera ninguno: no hay dividendos anunciados ni pagados en los últimos 12 meses.',
    estimated: 'Estimado: el dividendo del año pasado en la misma fecha un año después, todavía sin anunciar.',
    announced: 'Anunciado por la empresa (Yahoo Finance).',
  },
  analysts: {
    consensus: 'Consenso',
    count: 'Analistas',
    mean: 'Precio objetivo (medio)',
    low: 'Precio objetivo (mínimo)',
    high: 'Precio objetivo (máximo)',
    againstPrice: change => `${change} respecto al precio`,
    none: 'No hay recomendaciones de analistas.',
    recommendations: 'Recomendaciones de los analistas',
    ratings: {
      strong_buy: 'Compra fuerte',
      buy: 'Comprar',
      hold: 'Mantener',
      sell: 'Vender',
      strong_sell: 'Venta fuerte',
    },
    month: monthsAgo => (monthsAgo ? `Hace ${monthsAgo} ${plural(monthsAgo, 'mes', 'meses')}` : 'Este mes'),
  },
  holders: {
    major: 'Accionistas principales',
    breakdown: 'Desglose',
    institutional: 'Principales accionistas institucionales',
    holder: 'Accionista',
    reported: 'Fecha de la declaración',
    held: '% del capital',
    change: '% de cambio',
  },

  // --- Portfolio ----------------------------------------------------------------------
  portfolio: {
    tabs: {value: 'Valor', transactions: 'Operaciones', dividends: 'Dividendos'},
    asOf: day => `Valores a ${day}, la última fecha con precios de todas tus acciones`,
    waitingFor: symbols => `(faltan precios más recientes de ${symbols})`,
    empty: 'Tu cartera está vacía. Registra las acciones que has comprado en la pestaña Operaciones.',
    noShares: 'Ahora no tienes acciones; el gráfico muestra las que tuviste.',
    about: currency =>
      `Valores en ${currency}; las posiciones en otras divisas se convierten al tipo de cambio de cada día. El valor usa ` +
      'las acciones que tenías cada día, según tus compras y ventas. La "Inversión neta" es lo que pagaste por las ' +
      'compras menos lo que recibiste por las ventas. Las ganancias incluyen los dividendos cobrados en efectivo.',
    dayChange: 'Cambio del día',
    dayChangeOf: day => `Cambio del día (${day})`,
    dayChangeHelp: 'Cambio en la fecha de valoración respecto a la sesión anterior',
    gainIn: period => `Ganancia (${period})`,
    gainInHelp: 'Cambio del valor más los dividendos cobrados, sin contar las compras y ventas del periodo',
    dividendsIn: period => `Dividendos (${period})`,
    dividendsInHelp: 'Dividendos cobrados en efectivo en el periodo elegido',
    totalGain: 'Ganancia total',
    totalGainHelp: (scrip, purchased, dividends, sold) =>
      `Valor actual de tus acciones de scrip dividend (${scrip}) más el valor actual menos el valor de compra de las ` +
      `acciones que compraste (${purchased}) más los dividendos cobrados en efectivo (${dividends})` +
      `${sold ? ` más las ganancias de las acciones vendidas (${sold})` : ''}, desde tu primera compra.`,
    netInvestedHelp: 'Compras menos ventas',
    dividendsCollectedHelp: `${DIVIDENDS_COLLECTED}. Los scrip dividends cuentan como acciones.`,
    dividendYieldHelp: lastYear => `Dividendos en efectivo de los últimos 12 meses (${lastYear}) respecto al valor`,
    tooYoung: 'La cartera tiene menos de 12 meses.',
    growth: 'Crecimiento (últimos 12 meses)',
    growthHelp: (from, to) => `${XIRR} Desde el valor del ${from} hasta el ${to}.`,
    annualizedGrowth: 'Crecimiento anualizado',
    annualizedGrowthHelp: (since, underAYear) =>
      `${XIRR} Por año, desde tu primera compra el ${since}.` +
      (underAYear ? ' Hace menos de un año, así que la tasa anualizada puede parecer extrema.' : ''),
    onInvested: 'Ganancia sobre lo invertido (últimos 12 meses)',
    onInvestedHelp:
      `${ON_INVESTED} La ganancia de los últimos 12 meses dividida entre la inversión neta de hace un año; el dinero ` +
      'añadido durante el año no está en la base.',
    annualizedOnInvested: 'Ganancia anualizada sobre lo invertido',
    annualizedOnInvestedHelp: since =>
      `${ON_INVESTED} La ganancia total repartida por igual entre los años desde tu primera compra el ${since}, como si ` +
      'todo el dinero se hubiera invertido ese día.',
  },
  map: {
    colourBy: 'Color según',
    colours: {day: 'Día', period: 'Periodo', gain: 'Ganancia'},
    help: period => `Las columnas Día, ${period} y Ganancia de la tabla de abajo`,
    open: summary => `Abrir ${summary}`,
  },
  valueChart: {
    views: {total: 'Valor total', stock: 'Por empresa', gain: 'Ganancia'},
    about: {
      total:
        'el valor conjunto de tus acciones cada día, ese valor más los dividendos cobrados hasta entonces, el dinero que ' +
        'has puesto y los dividendos cobrados',
      stock: 'el mismo valor dividido por empresa',
      gain: 'el valor más los dividendos cobrados menos la inversión neta: lo que has ganado hasta ahora',
    },
    none: 'No hay historial de precios de este periodo.',
    short: since =>
      `Tu cartera empieza el ${since} (tu primera compra registrada), así que todavía casi no hay historial que dibujar. ` +
      'Si compraste antes, registra las fechas y los precios reales de tus compras en la pestaña Operaciones.',
    withDividends: 'Valor + dividendos',
    ofStocks: 'Valor de tus acciones',
    total: 'Total',
    titles: {
      total: currency => `Valor de tus acciones (${currency})`,
      stock: currency => `Valor por empresa (${currency})`,
      gain: currency => `Ganancia: valor + dividendos - inversión neta (${currency})`,
    },
  },
  holdings: {
    averageCost: 'Coste medio',
    cost: currency => `Valor de compra (${currency})`,
    value: currency => `Valor (${currency})`,
    weight: 'Peso',
    dividends: currency => `Dividendos en efectivo (${currency})`,
    scripShares: 'Acciones de scrip',
    day: 'Día',
  },
  dividends: {
    none: 'Todavía no hay dividendos. Registra las acciones que has comprado en la pestaña Operaciones.',
    about:
      'Los dividendos son brutos (antes de la retención de impuestos), por las acciones que tenías el día anterior a cada ' +
      'fecha ex-dividendo. Solo los dividendos en efectivo cuentan como dividendos cobrados. Los scrip dividends cuentan ' +
      'como las acciones que recibiste: no costaron nada, así que no son dinero invertido y bajan tu coste medio.',
    collectedHelp: DIVIDENDS_COLLECTED,
    lastYear: 'Últimos 12 meses',
    lastYearHelp: 'Dividendos cobrados en efectivo en los últimos 12 meses',
    yieldHelp: 'Dividendos en efectivo de los últimos 12 meses respecto al valor actual',
    asShares: 'Recibido en acciones',
    asSharesHelp: 'Valor de los scrip dividends, recibidos como acciones nuevas. No cuentan como dividendos cobrados.',
    views: {stock: 'Por empresa', total: 'Total'},
    captions: {
      stock:
        'Todos los dividendos recibidos: en efectivo (barras lisas) y en acciones de scrip (rayadas /). Solo los de ' +
        'efectivo cuentan como dividendos cobrados en las cifras y en el gráfico de valor.',
      total:
        'Totales por año de todos los dividendos recibidos: en efectivo y en acciones de scrip. Solo los de efectivo ' +
        'cuentan como dividendos cobrados en las cifras y en el gráfico de valor.',
    },
    perYear: currency => `Dividendos recibidos por año (${currency})`,
    totalPerYear: currency => `Total de dividendos recibidos por año (${currency})`,
    inChart: {cash: 'efectivo', scrip: 'scrip', total: 'total'},
    legend: {cash: 'Efectivo', scrip: 'Scrip'},
    history: 'Historial de dividendos',
    allTickers: 'Todos los tickers',
    receivedAsHelp: 'En efectivo, o en acciones nuevas en lugar de efectivo (scrip dividend)',
    perShareHelp: 'En la divisa del ticker',
    receivedAs: (symbol, date) => `Dividendo de ${symbol} del ${date} recibido en`,
    recorded:
      'Los scrip dividends registrados como operaciones siguen siendo scrip: para recibirlos en efectivo, elimina la ' +
      'operación Scrip dividend en Operaciones, o cambia su tipo.',
    totals: (payments, cash, scrip, suggested) =>
      `${payments} ${plural(payments, 'pago', 'pagos')}: ${cash} cobrados en efectivo; ${scrip} recibidos en acciones de ` +
      'scrip. Los dividendos en efectivo cuentan como dividendos cobrados; los scrip dividends cuentan como las acciones ' +
      `que recibiste. ${suggested} de los scrip ${plural(suggested, 'es una sugerencia', 'son sugerencias')}, porque ` +
      'cerca de la fecha ex-dividendo se registró una compra pequeña de la misma acción (por un valor parecido al ' +
      'dividendo); compruébalo. Puedes cambiar cómo se recibió cualquier pago, excepto los registrados como una operación ' +
      'Scrip dividend.',
  },
  futureDividends: {
    title: 'Dividendos futuros',
    groupBy: 'Agrupar por',
    groups: {month: 'Mes', year: 'Año'},
    none: 'Ninguna de tus posiciones actuales ha pagado dividendos en los últimos 12 meses.',
    expectedTo: month => `Esperado hasta ${month}`,
    expectedToHelp: year => `Desde hoy hasta el final de ${year}, el último año de la proyección`,
    nextYear: 'Próximos 12 meses',
    forwardYield: 'Rentabilidad estimada',
    forwardYieldHelp: 'Dividendos esperados en los próximos 12 meses respecto al valor actual',
    next: 'Próximo pago',
    nextHelp: (symbol, day) => `${symbol}, fecha ex-dividendo aproximada: ${day}`,
    payments: count => `Pagos esperados (${count})`,
    approximateDate: 'Fecha ex-dividendo (aprox.)',
    chart: {
      month: currency => `Dividendos esperados por mes (${currency})`,
      year: currency => `Dividendos esperados por año (${currency})`,
    },
    about:
      'Proyección desde hoy hasta diciembre del año que viene: cada empresa repite los dividendos por acción que pagó en ' +
      'los últimos 12 meses, en las mismas fechas, por las acciones que tienes hoy y a los tipos de cambio de hoy. ' +
      'Importes brutos, se paguen al final en efectivo o en acciones de scrip. No se prevén cambios en los dividendos, ' +
      'dividendos extraordinarios ni compras nuevas.',
  },

  // --- Transactions -------------------------------------------------------------------
  form: {
    introduction:
      'Registra tus compras y ventas; tus posiciones, coste medio, ganancias y dividendos se calculan a partir de ellas.',
    tickerHelp:
      'Un símbolo de Yahoo Finance. Las acciones de la bolsa de Madrid acaban en .MC, p. ej. TEF.MC. Las criptomonedas ' +
      'son como BTC-EUR.',
    tickerExample: 'p. ej. TEF.MC',
    typeHelp:
      'Plan de acciones: acciones compradas mediante un plan de tu empresa (p. ej. para empleados). Scrip dividend: ' +
      'acciones nuevas recibidas en lugar de un dividendo en efectivo; no cuestan nada.',
    sharesExample: 'p. ej. 100',
    priceHelp:
      'En la divisa del ticker. Déjalo vacío para usar el precio de cierre de ese día. En un scrip dividend, lo que valía ' +
      'cada acción recibida.',
    daysClose: 'Cierre del día',
    record: 'Registrar',
    checkValues: names => `Revisa estos valores: ${names}.`,
    twoWays: (field, written, withDecimals, without) =>
      `${field}: "${written}" se puede leer de dos formas: escribe ${withDecimals} o ${without}.`,
    enterTicker: 'Indica un ticker.',
    enterDate: 'Indica la fecha.',
    recorded: {
      buy: (shares, symbol, date, price) => `Compra registrada: ${shares} ${symbol} el ${date} a ${price}.`,
      company_equity: (shares, symbol, date, price) =>
        `Compra registrada (plan de acciones): ${shares} ${symbol} el ${date} a ${price}.`,
      sell: (shares, symbol, date, price) => `Venta registrada: ${shares} ${symbol} el ${date} a ${price}.`,
      scrip: (shares, symbol, date, price) =>
        `Scrip dividend registrado: ${shares} ${symbol} el ${date}, con un valor de ${price} por acción.`,
    },
  },
  history: {
    title: count => `Historial de operaciones (${count})`,
    none: 'Todavía no hay operaciones.',
    delete: 'Eliminar',
    changeType: 'Cambiar tipo',
    typeOf: transaction => `Tipo de ${transaction}`,
    changeTo: type => `Registrada como ${type}. Cambiar a:`,
    changed: (shares, symbol, date, type) => `${shares} ${symbol} del ${date}: tipo cambiado a ${type}.`,
    markedAsCash: date => `Su dividendo del ${date} está marcado ahora como Efectivo.`,
    recognized: date =>
      `Se muestra como Scrip porque cuenta como las acciones del dividendo del ${date}. Si lo recibiste en efectivo, ` +
      'elige Efectivo para él en el Historial de dividendos.',
    types: {buy: 'Compra', sell: 'Venta', company_equity: 'Plan de acciones', scrip: 'Scrip', split: 'Split'},
    companyEquityHelp: 'Acciones compradas mediante un plan de acciones de la empresa',
    scripHelp: 'Acciones recibidas como scrip dividend',
    recognizedHelp:
      'Registrada como Compra, pero cuenta como las acciones de un scrip dividend: es la compra de valor más parecido a un ' +
      'dividendo marcado como scrip en el Historial de dividendos. Si recibiste ese dividendo en efectivo, elige Efectivo ' +
      'para él allí.',
    notCounted: ', no cuenta',
    leftOutHelp: (ratio, shares) => `Split ${ratio}. Elegiste no contarlo: añadiría ${shares} acciones`,
    addedHelp: ratio => `Split ${ratio}: acciones añadidas sin coste`,
    removedHelp: ratio => `Split ${ratio}: acciones quitadas sin coste`,
    count: 'Contar',
    dontCount: 'No contar',
    countSplit: (symbol, date) => `Contar el split de ${symbol}, ${date}`,
    dontCountSplit: (symbol, date) => `No contar el split de ${symbol}, ${date}`,
    about:
      'Los precios y los importes están en la divisa de cada ticker, como se registraron. **Scrip**: acciones recibidas ' +
      'como scrip dividend, registradas con el tipo Scrip dividend, o la compra de la misma acción de valor más parecido a ' +
      'un dividendo, cerca de su fecha ex-dividendo, si ese dividendo está marcado como scrip en el Historial de ' +
      'dividendos de Mi cartera (cámbialo allí a Efectivo para que sea una compra normal). Cuentan como acciones gratis: ' +
      'su importe no es dinero invertido y no añade coste. Cambiar tipo corrige cómo se registró una operación, con el ' +
      'precio que tiene; para corregir cualquier otra cosa, elimínala y regístrala de nuevo. **Plan de acciones**: ' +
      'acciones compradas mediante un plan de la empresa; cuentan como una compra normal al precio registrado. **Split**: ' +
      'acciones que un split añadió (o un contrasplit quitó) a las que tenías el día anterior, redondeadas hacia abajo a ' +
      'acciones enteras; vienen del propio split, no cuestan nada y no se pueden eliminar. No contar deja fuera las de un ' +
      'split, si registraste tú las mismas acciones o no las recibiste.',
  },
  splits: {
    label: (symbol, date) => `Split de ${symbol}, ${date}`,
    title: '¿Son las mismas acciones?',
    question: {
      buy: (symbol, date, added, recorded, recordedOn) =>
        `El split de ${symbol} del ${date} ya añadió ${added} acciones, y registraste una compra de ${recorded} el ` +
        `${recordedOn}. Si son las mismas, cuentan dos veces.`,
      scrip: (symbol, date, added, recorded, recordedOn) =>
        `El split de ${symbol} del ${date} ya añadió ${added} acciones, y registraste un scrip dividend de ${recorded} el ` +
        `${recordedOn}. Si son las mismas, cuentan dos veces.`,
    },
    same: 'Son las mismas: no contar el split',
    different: 'Son distintas: contar las dos',
    more: count => `Y ${count} ${plural(count, 'pregunta más como esta', 'preguntas más como estas')}.`,
    bothCount: (symbol, date) =>
      `El split de ${symbol} del ${date} y las acciones que registraste cuentan, como antes.`,
    countsAgain: (symbol, date, shares) =>
      `El split de ${symbol} del ${date} vuelve a contar: añade ${shares} acciones.`,
    noLonger: (symbol, date, shares) => `El split de ${symbol} del ${date} ya no cuenta: ${shares} acciones menos.`,
    atPrice: date =>
      `Las que registraste el ${date} cuentan al precio que registraste. Si fueron gratis, cambia su tipo a Scrip dividend.`,
  },
  exporting: {
    title: 'Exportar',
    unprotected: 'Los archivos tienen tus datos financieros y no están protegidos: guárdalos en un lugar seguro.',
    formats: {
      csv: 'Operaciones y dividendos marcados',
      xlsx: 'Resumen, posiciones y operaciones',
      pdf: 'Un informe para leer. No se puede importar',
    },
    nothing: 'Todavía no hay nada que exportar.',
    busy: 'Preparando…',
    preparing: format => `Preparando el archivo ${format}…`,
    notDownloaded: format => `No se ha descargado el archivo ${format}.`,
  },
  importing: {
    button: 'Importar',
    title: 'Importar operaciones',
    introduction:
      'Elige un archivo CSV o Excel (.xlsx), como los que da Exportar. Sus operaciones y dividendos marcados se añaden a ' +
      'los tuyos: no se cambia ni se elimina nada, y ves lo que se va a añadir antes de que se registre.',
    limits: 'Hasta 5 MB, 5.000 filas y 50 tickers que todavía no estén en la aplicación.',
    choose: 'Elegir un archivo',
    chooseAnother: 'Elegir otro archivo',
    checkAgain: 'Comprobarlo otra vez',
    checking: 'Comprobando el archivo…',
    downloading: (number, total, symbol) => `Descargando ${number} de ${total}: ${symbol}…`,
    file: 'Archivo:',
    things: (transactions, choices, written) =>
      [
        transactions && `${written(transactions)} ${plural(transactions, 'operación', 'operaciones')}`,
        choices && `${written(choices)} ${plural(choices, 'elección', 'elecciones')}`,
      ]
        .filter(Boolean)
        .join(' y '),
    added: things => `Se han añadido ${things}.`,
    adding: things => `Añadiendo ${things}…`,
    add: things => `Añadir ${things}`,
    changed:
      'Tu cartera ha cambiado desde que se comprobó el archivo, así que no se ha importado nada. Esto es lo que haría ahora.',
    uncertain:
      'No se sabe si el archivo se ha importado. Compruébalo otra vez: lo que se haya registrado aparecerá como ya ' +
      'registrado.',
    tooLarge: 'El archivo ocupa más de 5 MB. Divídelo en varios e importa primero las filas más antiguas.',
    unreadable: 'No se ha podido leer el archivo. Vuelve a elegirlo.',
    nothingUntilCorrected:
      'No se puede importar nada hasta corregir esto. Corrígelo en el archivo, guárdalo y vuelve a elegirlo.',
    wrong: 'Qué está mal',
    where: 'Dónde',
    problem: 'Problema',
    row: 'Fila',
    rowAt: row => `Fila ${row}`,
    rowsAt: rows => `Filas ${rows}`,
    rowInSheet: (sheet, row) => `${sheet}, fila ${row}`,
    someRows: (rows, more) => `${rows} y ${more} más`,
    unknownTicker: symbol => `Yahoo Finance no tiene datos de "${symbol}". Corrige el ticker.`,
    later: count =>
      `El archivo tiene además ${count} ${plural(count, 'ticker', 'tickers')} cuyos datos se descargarán cuando esto esté ` +
      'bien.',
    nothingToAdd: 'Todo lo que hay en el archivo ya está registrado: no hay nada que añadir.',
    nothingToAddKept: 'No hay nada que añadir: todo lo del archivo ya está registrado, o marcado de la otra forma.',
    unusedColumns: columns => `Estas columnas no se usan: ${columns}.`,
    missingRates: rates =>
      'No se ha podido descargar un tipo de cambio. Después de importar, tu cartera no se podrá valorar hasta que se ' +
      `cargue con \`make load TICKERS="${rates}"\`.`,
    farPrices: (rows, count) =>
      `Revisa el precio en ${plural(count, 'la fila', 'las filas')} ${rows}: está muy lejos del cierre de ese día. Una hoja ` +
      'de cálculo puede haber tomado una coma decimal por una de miles.',
    retyped: (rows, count) =>
      `Revisa ${plural(count, 'la fila', 'las filas')} ${rows}: ${plural(count, 'ya está registrada', 'ya están registradas')} con otro tipo, quizá ` +
      `porque ${plural(count, 'la', 'las')} cambiaste después de exportar el archivo. Si confirmas, ${plural(count, 'se añade', 'se añaden')} también.`,
    likeSplit: (rows, count) =>
      `Revisa ${plural(count, 'la fila', 'las filas')} ${rows}: ${plural(count, 'parece', 'parecen')} acciones que un split ` +
      'ya añade, y contarían dos veces. Después de importar, la página pregunta si son las mismas.',
    toAdd: 'Por añadir',
    choicesToAdd: 'Elecciones de dividendos por añadir',
    choicesKept: 'Elecciones de dividendos registradas de la otra forma, que se quedan como están',
    skipped: 'Ya registradas, y omitidas',
    choicesSkipped: 'Elecciones de dividendos ya registradas, y omitidas',
    recordedAs: type => `(ya registrada como ${type})`,
    likeSplitOf: date => `(como el split del ${date})`,
    daysClose: '(cierre del día)',
    closedAt: price => `(ese día cerró a ${price})`,
    noDividend: '(no hay ningún dividendo en esta fecha, así que no cambia nada)',
    showOthers: count => `Mostrar las otras ${count}`,
  },

  // --- Copilot ------------------------------------------------------------------------
  copilot: {
    close: 'Cerrar Copilot',
    notice:
      'Tus preguntas, y los datos de tu cartera que hacen falta para responderlas, van a OpenRouter y al proveedor de IA ' +
      'que elige, que pueden guardarlos o entrenar con ellos. No se envían tu nombre ni tu correo. Las respuestas pueden ' +
      'ser erróneas y no son consejos de inversión.',
    notConfigured:
      'Copilot no está configurado: necesita una clave de OpenRouter. Ponla en `.env` como `OPENROUTER_API_KEY`, reinicia ' +
      'la aplicación y recarga esta página.',
    conversation: 'Conversación',
    introduction:
      'Pregunta por tu cartera o tus tickers, por ejemplo: «¿Cómo ha evolucionado mi cartera en el último mes?»',
    working: 'Trabajando en ello…',
    question: 'Pregunta',
    placeholder: 'Pregunta a Copilot',
    send: 'Enviar',
    failed: label => `${label} (ha fallado)`,
    stopped: 'Parado.',
    tooMuchData: 'Esto necesita demasiados datos. Pide algo más sencillo, o por partes.',
    tooManySteps: 'Esto necesita demasiados pasos. Pide algo más sencillo, o por partes.',
    unknownResult:
      'No ha habido una respuesta clara, así que puede haberse hecho o no. Comprueba la página antes de volver a intentarlo.',
    stoppedByChange: 'La conversación se ha parado por el cambio de arriba.',
    tools: {
      portfolio: period => `Cartera, ${period}`,
      transactions: symbol => (symbol ? `Operaciones de ${symbol}` : 'Operaciones'),
      dividends: symbol => (symbol ? `Dividendos recibidos de ${symbol}` : 'Dividendos recibidos'),
      expectedDividends: 'Dividendos esperados',
      alerts: symbol => (symbol ? `Alertas de ${symbol}` : 'Alertas'),
      followed: 'Tickers que sigues',
      glance: symbol => `${symbol} de un vistazo`,
      prices: (symbol, period) => `Precios de ${symbol}, ${period}`,
      technical: symbol => `Análisis técnico de ${symbol}`,
      indicators: (symbol, period) => `Indicadores de ${symbol}, ${period}`,
      statement: (symbol, statement) => `${statement} de ${symbol}`,
      tickerDividends: symbol => `Dividendos de ${symbol}`,
      analysts: symbol => `Analistas sobre ${symbol}`,
      holders: symbol => `Accionistas de ${symbol}`,
      news: symbol => `Noticias de ${symbol}`,
      transaction: symbol => `Operación de ${symbol}`,
      follow: symbol => `Seguir ${symbol}`,
      dividend: (symbol, date) => `Dividendo de ${symbol}, ${date}`,
      file: format => `Cartera en un archivo, ${format}`,
    },
    change: {
      confirm: 'Confirmar',
      sending: 'Enviando…',
      done: 'Hecho',
      cancelled: 'Cancelado. No se ha cambiado nada.',
    },
    download: {
      confirm: 'Descargar',
      sending: 'Preparando el archivo…',
      done: 'Descargado. Tu navegador tiene el archivo.',
      cancelled: 'Cancelado. No se ha descargado ningún archivo.',
    },
    record: '¿Registrar esta operación?',
    daysClose: 'El cierre de ese día',
    inItsCurrency: price => `${price}, en la divisa del ticker`,
    alsoFollowed: symbol => `No sigues ${symbol}: también empezarás a seguirlo.`,
    newData: 'Si sus datos todavía no están guardados, se descargarán de Yahoo Finance.',
    likeSplit: (shares, symbol, date) =>
      `Se parecen a las ${shares} acciones que ya añadió el split de ${symbol} del ${date}. Si son las mismas, cuentan ` +
      'dos veces: indícalo en Operaciones, en Mi cartera.',
    follow: '¿Seguir este ticker?',
    alreadyFollowed: symbol => `Ya sigues ${symbol}.`,
    dividendKind: '¿Cambiar cómo se recibió este dividendo?',
    noDividend: (symbol, date) => `No se recibió ningún dividendo de ${symbol} con la fecha ex-dividendo ${date}.`,
    recordedDividend:
      'Ese dividendo está registrado como una operación Scrip dividend, que habría que eliminar antes, o cambiar a otro ' +
      'tipo.',
    downloadFile: '¿Descargar este archivo?',
    format: 'Formato',
    contents: 'Contenido',
    wholePortfolio: 'Toda tu cartera',
    wholePortfolioToRead: 'Toda tu cartera: un informe para leer, que no se puede importar',
    unprotected: 'El archivo tiene tus datos financieros y no está protegido: guárdalo en un lugar seguro.',
  },
};
