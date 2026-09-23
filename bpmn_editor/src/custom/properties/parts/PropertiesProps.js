import { html } from 'htm/preact';
import { TextFieldEntry } from '@bpmn-io/properties-panel';
import { useService } from 'bpmn-js-properties-panel';

export function PropertiesField(props) {
  const { element, id } = props;

  const modeling = useService('modeling');
  const debounce = useService('debounceInput');
  const translate = useService('translate');

  const getValue = () => element.businessObject.properties || '';

  const setValue = (value) => {
    modeling.updateProperties(element, {
      properties: value || undefined
    });
  };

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