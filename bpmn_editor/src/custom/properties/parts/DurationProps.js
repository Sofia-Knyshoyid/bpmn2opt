import { html } from 'htm/preact';
import { TextFieldEntry } from '@bpmn-io/properties-panel';
import { useService } from 'bpmn-js-properties-panel';

export function DurationField(props) {
  const { element, id } = props;

  const modeling = useService('modeling');
  const debounce = useService('debounceInput');
  const translate = useService('translate');

  const getValue = () => element.businessObject.duration ?? '';

  const setValue = (value) => {
    modeling.updateProperties(element, {
      duration: value === '' ? undefined : parseInt(value, 10)
    });
  };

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