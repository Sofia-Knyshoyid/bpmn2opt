import { html } from 'htm/preact';
import { TextFieldEntry } from '@bpmn-io/properties-panel';
import { useService } from 'bpmn-js-properties-panel';

export function PropertiesField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var debounce = useService('debounceInput');
  var translate = useService('translate');

  function getValue() {
    return element.businessObject.additionalProperties || '';
  }

  function setValue(value) {
    modeling.updateProperties(element, {
      additionalProperties: value || undefined
    });
  }

  return html`
    <${TextFieldEntry}
      id=${id}
      element=${element}
      label=${translate('Additional properties (e.g. color=Red, severity=3)')}
      getValue=${getValue}
      setValue=${setValue}
      debounce=${debounce}
    />
  `;
}