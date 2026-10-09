import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';
import { getBusinessObject } from 'bpmn-js/lib/util/ModelUtil';

/**
 * Data Object properties:
 * when checkbox "Sets the value of the parameter" is checked:
 *  dropdown "What is known?"
 *     - only range (default), only the list of possible values
 *     - value and range, a concrete value and the list of possible values
 */
export function DataObjectField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var translate = useService('translate');

  var bo = getBusinessObject(element);

  // is the checkbox checked?
  var sets = bo.setsParameter === 'true' || bo.setsParameter === true;

  // Mode: onlyRange (default) or valueAndRange
  var knownMode = bo.knownMode === 'valueAndRange' ? 'valueAndRange' : 'onlyRange';

  var paramName = bo.parameterName || '';
  var paramValue = bo.parameterValue || '';

  // Range is stored in XML as a comma-separated string: "RED,GREEN,BLUE"
  // Split into an array for display
  // If empty show one empty field
  var displayRange = [];
  if (bo.parameterRange) {
    displayRange = String(bo.parameterRange).split(',');
  }
  if (displayRange.length === 0) {
    displayRange = [''];
  }

  // take array of values, drop empty ones, join with commas
  // or write undefined if nothing left
  function saveRange(list) {
    var nonEmpty = list
      .map(function (v) { return String(v || '').trim(); })
      .filter(function (v) { return v !== ''; });

    modeling.updateProperties(element, {
      parameterRange: nonEmpty.length ? nonEmpty.join(',') : undefined
    });
  }

  function onToggle(e) {
    if (e.target.checked) {
      // turned on: default mode is only range
      modeling.updateProperties(element, {
        setsParameter: 'true',
        knownMode: 'onlyRange'
      });
    } else {
      // turned off: clear everything related
      modeling.updateProperties(element, {
        setsParameter: undefined,
        knownMode: undefined,
        parameterName: undefined,
        parameterValue: undefined,
        parameterRange: undefined
      });
    }
  }

  function onKnownMode(e) {
    var mode = e.target.value;
    var updates = { knownMode: mode };

    // When switching to "only range", clear the concrete value
    // keep parameter name, still need to know what parameter this data object represents
    if (mode === 'onlyRange') {
      updates.parameterValue = undefined;
    }

    modeling.updateProperties(element, updates);
  }

  // parameter = value (in valueAndRange mode)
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


  function onRangeChange(index, value) {
    var next = displayRange.slice();
    next[index] = value;
    saveRange(next);
  }

  function addRangeValue() {
    var next = displayRange.slice();
    next.push('');
    // save as-is (with trailing empty slot)
    // so the panel shows the new empty field
    modeling.updateProperties(element, {
      parameterRange: next.join(',')
    });
  }

  function removeRangeValue(index) {
    var next = displayRange.slice();
    next.splice(index, 1);
    if (next.length === 0) {
      next = [''];
    }
    saveRange(next);
  }

  return html`
    <div class="bio-properties-panel-entry" data-entry-id=${id} style="padding: 8px 12px;">

      <!-- Checkbox -->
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
            <!-- Dropdown: only range / value and range -->
            <div style="margin-top:12px;">
              <label style="display:block;font-size:13px;margin-bottom:6px;font-weight:600;">
                ${translate('What is known?')}
              </label>
              <select
                value=${knownMode}
                onChange=${onKnownMode}
                style="width:100%;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
              >
                <option value="onlyRange">${translate('only range')}</option>
                <option value="valueAndRange">${translate('value and range')}</option>
              </select>
            </div>

                        <!-- Parameter name (always when checkbox is on) -->
            <div style="margin-top:12px;">
              <label style="display:block;font-size:13px;margin-bottom:6px;font-weight:600;">
                ${translate('Parameter')}
              </label>
              <input
                type="text"
                placeholder=${translate('parameter')}
                value=${paramName}
                onInput=${onParamName}
                style="width:100%;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
              />
            </div>

            <!-- Value (only when "value and range" is selected) -->
            ${knownMode === 'valueAndRange'
              ? html`
                  <div style="margin-top:12px;">
                    <label style="display:block;font-size:13px;margin-bottom:6px;font-weight:600;">
                      ${translate('Value')}
                    </label>
                    <input
                      type="text"
                      placeholder=${translate('value')}
                      value=${paramValue}
                      onInput=${onParamValue}
                      style="width:100%;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
                    />
                  </div>
                `
              : null}

            <!-- Range list -->
            <div style="margin-top:14px;">
              <div style="font-size:13px;font-weight:600;margin-bottom:8px;">
                ${translate('Range')}
              </div>

              ${displayRange.map(function (val, index) {
                return html`
                  <div
                    style="display:flex;align-items:center;gap:6px;margin-bottom:6px;"
                    key=${'r-' + index}
                  >
                    <input
                      type="text"
                      placeholder=${translate('value') + ' ' + (index + 1)}
                      value=${val}
                      onInput=${function (e) { onRangeChange(index, e.target.value); }}
                      style="flex:1;padding:6px 8px;border:1px solid #ced4da;border-radius:4px;font-size:13px;"
                    />
                    ${displayRange.length > 1
                      ? html`
                          <button
                            type="button"
                            onClick=${function () { removeRangeValue(index); }}
                            style="padding:4px 8px;border:1px solid #f1aeb5;border-radius:4px;background:#fff;color:#c92a2a;cursor:pointer;font-size:12px;"
                          >
                            x
                          </button>
                        `
                      : null}
                  </div>
                `;
              })}

              <button
                type="button"
                onClick=${addRangeValue}
                style="margin-top:4px;padding:5px 10px;border:1px solid #ced4da;border-radius:4px;background:#fff;cursor:pointer;font-size:12px;"
              >
                +
              </button>
            </div>

            <p style="margin-top:10px;font-size:12px;color:#666;line-height:1.4;">
              ${translate('One data object represents one parameter. Range is the set of possible values.')}
            </p>
          `
        : null}
    </div>
  `;
}