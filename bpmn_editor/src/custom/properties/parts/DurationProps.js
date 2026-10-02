import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';

function toNonNegativeInt(value) {
  if (value === '' || value === null || value === undefined) {
    return '1';
  }
  var n = parseInt(String(value), 10);
  if (isNaN(n) || n < 0) {
    return '0';
  }
  return String(n);
}

export function DurationField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var translate = useService('translate');

  var raw = element.businessObject.duration;
  var value = raw === undefined || raw === null || raw === '' ? '1' : String(raw);

  function onInput(e) {
    var next = e.target.value;
    if (next === '') {
      modeling.updateProperties(element, { duration: undefined });
      return;
    }
    if (!/^\d+$/.test(next)) {
      return;
    }
    modeling.updateProperties(element, {
      duration: toNonNegativeInt(next)
    });
  }

  function onBlur(e) {
    var next = toNonNegativeInt(e.target.value);
    modeling.updateProperties(element, {
      duration: next
    });
  }

  return html`
    <div class="bio-properties-panel-entry" data-entry-id=${id}>
      <label for=${id} class="bio-properties-panel-label">
        ${translate('Duration (time units, e.g. minutes)')}
      </label>
      <input
        id=${id}
        type="number"
        min="0"
        step="1"
        class="bio-properties-panel-input"
        value=${value}
        onInput=${onInput}
        onBlur=${onBlur}
      />
    </div>
  `;
}