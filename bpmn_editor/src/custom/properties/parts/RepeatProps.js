import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';

var DEFAULT_AFTER = '10';
var DEFAULT_WINDOW = '10';

function clampInt(value, min, max, fallback) {
  var n = parseInt(String(value), 10);
  if (isNaN(n)) {
    return String(fallback);
  }
  if (n < min) n = min;
  if (n > max) n = max;
  return String(n);
}


// for repeating task there is a checkbox Repeats,
// when checked:
//  - repeat every (int >= 1) - time after the end of the last execution
//  - time window (int 1..100) - % of repeat every

export function RepeatField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var translate = useService('translate');

  var bo = element.businessObject;
  var repeats = bo.repeats === 'true' || bo.repeats === true;

  var after = bo.repeatAfter == null || bo.repeatAfter === '' ? '' : String(bo.repeatAfter);
  var win = bo.timeWindow == null || bo.timeWindow === '' ? '' : String(bo.timeWindow);

  // preview of the numerical window (floor)
  var preview = null;
  if (after !== '' && win !== '') {
    var a = parseInt(after, 10);
    var w = parseInt(win, 10);
    if (!isNaN(a) && !isNaN(w)) {
      preview = Math.floor((a * w) / 100);
    }
  }

  function onToggle(e) {
    if (e.target.checked) {
      modeling.updateProperties(element, {
        repeats: 'true',
        repeatAfter: DEFAULT_AFTER,
        timeWindow: DEFAULT_WINDOW
      });
    } else {
      modeling.updateProperties(element, {
        repeats: undefined,
        repeatAfter: undefined,
        timeWindow: undefined
      });
    }
  }

  function onAfterInput(e) {
    var next = e.target.value;
    if (next === '') {
      modeling.updateProperties(element, { repeatAfter: undefined });
      return;
    }
    if (!/^\d+$/.test(next)) {
      return;
    }
    modeling.updateProperties(element, { repeatAfter: next });
  }

  function onAfterBlur(e) {
    modeling.updateProperties(element, {
      repeatAfter: clampInt(e.target.value, 1, 1000000, DEFAULT_AFTER)
    });
  }

  function onWindowInput(e) {
    var next = e.target.value;
    if (next === '') {
      modeling.updateProperties(element, { timeWindow: undefined });
      return;
    }
    if (!/^\d+$/.test(next)) {
      return;
    }
    modeling.updateProperties(element, { timeWindow: next });
  }

  function onWindowBlur(e) {
    modeling.updateProperties(element, {
      timeWindow: clampInt(e.target.value, 1, 100, DEFAULT_WINDOW)
    });
  }

  var inputStyle = 'width:100%;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;';

  return html`
    <div class="bio-properties-panel-entry" data-entry-id=${id} style="padding: 8px 12px;">
      <label style="display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;">
        <input type="checkbox" checked=${repeats} onChange=${onToggle} />
        ${translate('Repeats')}
      </label>

      ${repeats
        ? html`
            <div style="margin-top:12px;">
              <label style="display:block;font-size:13px;margin-bottom:6px;font-weight:600;">
                ${translate('Repeats every (time units after the end of the last execution)')}
              </label>
              <input
                type="number"
                min="1"
                step="1"
                value=${after}
                onInput=${onAfterInput}
                onBlur=${onAfterBlur}
                style=${inputStyle}
              />
            </div>

            <div style="margin-top:12px;">
              <label style="display:block;font-size:13px;margin-bottom:6px;font-weight:600;">
                ${translate('Time window (% of "repeats every", 1..100)')}
              </label>
              <input
                type="number"
                min="1"
                max="100"
                step="1"
                value=${win}
                onInput=${onWindowInput}
                onBlur=${onWindowBlur}
                style=${inputStyle}
              />
            </div>

            <p style="margin-top:10px;font-size:12px;color:#666;line-height:1.4;">
              ${translate('The next execution must start within the window around the repeat moment.')}
              ${preview !== null ? html`<br />${translate('Window')}: ± ${preview}` : null}
            </p>
          `
        : null}
    </div>
  `;
}