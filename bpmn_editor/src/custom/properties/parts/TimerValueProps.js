import { html } from 'htm/preact';
import { useService } from 'bpmn-js-properties-panel';
import { getBusinessObject } from 'bpmn-js/lib/util/ModelUtil';

function toNonNegativeInt(value) {
  if (value === '' || value === null || value === undefined) {
    return '0';
  }
  var n = parseInt(String(value), 10);
  if (isNaN(n) || n < 0) {
    return '0';
  }
  return String(n);
}

/**
 * Only "Value" for Intermediate Timer Event.
 * Type is always Duration, no need to show type field.
 * Stored in sor:timerValue and synced into bpmn:timeDuration when possible.
 */
export function TimerValueField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var bpmnFactory = useService('bpmnFactory');
  var translate = useService('translate');

  var bo = getBusinessObject(element);
  var raw = bo.timerValue;
  var value = raw === undefined || raw === null || raw === '' ? '0' : String(raw);

  function ensureTimerDefinition(businessObject) {
    var defs = businessObject.eventDefinitions || [];
    var timerDef = null;
    for (var i = 0; i < defs.length; i++) {
      if (defs[i].$type === 'bpmn:TimerEventDefinition') {
        timerDef = defs[i];
        break;
      }
    }
    if (!timerDef) {
      timerDef = bpmnFactory.create('bpmn:TimerEventDefinition');
      modeling.updateProperties(element, {
        eventDefinitions: [timerDef]
      });
      defs = getBusinessObject(element).eventDefinitions || [];
      for (var j = 0; j < defs.length; j++) {
        if (defs[j].$type === 'bpmn:TimerEventDefinition') {
          timerDef = defs[j];
          break;
        }
      }
    }
    return timerDef;
  }

  function syncTimeDuration(intStr) {
    try {
      var businessObject = getBusinessObject(element);
      var timerDef = ensureTimerDefinition(businessObject);
      if (!timerDef) return;

      var body = 'PT' + intStr + 'M';
      var formal = bpmnFactory.create('bpmn:FormalExpression', { body: body });

      timerDef.timeDate = undefined;
      timerDef.timeCycle = undefined;
      timerDef.timeDuration = formal;

      modeling.updateModdleProperties(element, timerDef, {
        timeDuration: formal,
        timeDate: undefined,
        timeCycle: undefined
      });
    } catch (e) {
      console.warn('Could not sync timeDuration', e);
    }
  }

  function applyValue(intStr) {
    modeling.updateProperties(element, {
      timerValue: intStr
    });
    syncTimeDuration(intStr);
  }

  function onInput(e) {
    var next = e.target.value;
    if (next === '') {
      modeling.updateProperties(element, { timerValue: undefined });
      return;
    }
    if (!/^\d+$/.test(next)) {
      return;
    }
    applyValue(toNonNegativeInt(next));
  }

  function onBlur(e) {
    applyValue(toNonNegativeInt(e.target.value));
  }

  return html`
    <div class="bio-properties-panel-entry" data-entry-id=${id}>
      <label for=${id} class="bio-properties-panel-label">
        ${translate('Value (time units, always Duration)')}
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
      <div class="bio-properties-panel-description" style="margin-top:4px;font-size:12px;color:#666;">
        ${translate('Delays the process for a specified time. Type is always Duration.')}
      </div>
    </div>
  `;
}