import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';
import { getBusinessObject } from 'bpmn-js/lib/util/ModelUtil';

/**
 * Data Object properties:
 * - checkbox "sets the value of the parameter"
 * - if checked: parameter name + value
 */
export function DataObjectField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var translate = useService('translate');

  var bo = getBusinessObject(element);
  var sets = bo.setsParameter === 'true' || bo.setsParameter === true;
  var paramName = bo.parameterName || '';
  var paramValue = bo.parameterValue || '';

  function onToggle(e) {
    var checked = e.target.checked;
    if (checked) {
      modeling.updateProperties(element, {
        setsParameter: 'true'
      });
    } else {
      modeling.updateProperties(element, {
        setsParameter: undefined,
        parameterName: undefined,
        parameterValue: undefined
      });
    }
  }

  function onParamName(e) {
    modeling.updateProperties(element, {
      parameterName: e.target.value || undefined
    });
  }

  function onParamValue(e) {
    modeling.updateProperties(element, {
      parameterValue: e.target.value || undefined
    });
  }

  return html`
    <div class="bio-properties-panel-entry" data-entry-id=${id} style="padding: 8px 12px;">
      <label style="display:flex;align-items:center;gap:8px;font-size:13px;cursor:pointer;">
        <input
          type="checkbox"
          checked=${sets}
          onChange=${onToggle}
        />
        ${translate('Sets the value of the parameter')}
      </label>

      ${sets
        ? html`
            <div style="margin-top:12px;display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <input
                type="text"
                placeholder=${translate('parameter')}
                value=${paramName}
                onInput=${onParamName}
                style="flex:1;min-width:100px;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
              />
              <span style="font-weight:600;">=</span>
              <input
                type="text"
                placeholder=${translate('value')}
                value=${paramValue}
                onInput=${onParamValue}
                style="flex:1;min-width:100px;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
              />
            </div>
            <p style="margin-top:8px;font-size:12px;color:#666;line-height:1.4;">
              ${translate('One data object represents one parameter. Example: color = RED')}
            </p>
          `
        : null}
    </div>
  `;
}