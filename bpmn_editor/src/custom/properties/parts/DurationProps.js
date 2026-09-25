import { html } from 'htm/preact';
import { TextFieldEntry } from '@bpmn-io/properties-panel';
import { useService } from 'bpmn-js-properties-panel';

export function DurationField(props) {
  var element = props.element;
  var id = props.id;

  var modeling = useService('modeling');
  var debounce = useService('debounceInput');
  var translate = useService('translate');

  function getValue() {
    return element.businessObject.duration || '';
  }

  function setValue(value) {
    modeling.updateProperties(element, {
      duration: value === '' ? undefined : String(value)
    });
  }

  return html`
    <${TextFieldEntry}
      id=${id}
      element=${element}
      label=${translate('Duration (minutes)')}
      getValue=${getValue}
      setValue=${setValue}
      debounce=${debounce}
    />
  `;
}