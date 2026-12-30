import type {ExportFormat} from '../../api/client';
import {Icon} from '../../components/Icon';
import {useExporting} from '../../components/Layout';
import {Menu, MenuOption} from '../../components/Menu';
import {placeBelow} from '../../components/placing';
import {EXPORT_FORMATS} from '../../labels';
import {t} from '../../texts';

/** Download the portfolio as a file. What goes wrong is said by the bar, as it can happen on another page. */
export function ExportMenu({empty}: {empty: boolean}) {
  const exporting = useExporting();
  const texts = t().exporting;
  const preparing = exporting.isPending ? texts.preparing(EXPORT_FORMATS[exporting.variables]) : '';
  const label = (
    <>
      <Icon name="export" />
      <span className="whole">
        {preparing ? texts.busy : texts.title}
        <Icon name="open" small />
      </span>
    </>
  );
  return (
    <div className={preparing ? 'export preparing' : 'export'}>
      <Menu
        label={label}
        name={preparing || texts.title}
        title={texts.title}
        notice={empty ? texts.nothing : texts.unprotected}
        placing={placeBelow}
        disabled={exporting.isPending}
      >
        {!empty &&
          (Object.keys(EXPORT_FORMATS) as ExportFormat[]).map(format => (
            <MenuOption key={format} onChoose={() => exporting.mutate(format)}>
              <span className="format">
                {EXPORT_FORMATS[format]} <small>{texts.formats[format]}</small>
              </span>
            </MenuOption>
          ))}
      </Menu>
      <span role="status" className="only-heard">
        {preparing}
      </span>
    </div>
  );
}
