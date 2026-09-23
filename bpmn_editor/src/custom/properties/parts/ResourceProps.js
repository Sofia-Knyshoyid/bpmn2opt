import { html } from 'htm/preact';
import { SelectEntry } from '@bpmn-io/properties-panel';
import { useService } from 'bpmn-js-properties-panel';

const RESOURCES = [
  { label: '— none —', value: '' },
  { label: 'Nurse', value: 'nurse' },
  { label: 'Doctor', value: 'doctor' },
  { label: 'Specialist', value: 'specialist' },
  { label: 'Admin / Receptionist', value: 'admin' },
  { label: 'Chief', value: 'chief' }
];

export function ResourceField(props) {
  const { element, id } = props;

  const modeling = useService('modeling');
  const translate = useService('translate');

  const getValue = () => element.businessObject.requiredResource || '';

  const setValue = (value) => {
    modeling.updateProperties(element, {
      requiredResource: value || undefined
    });
  };

  const getOptions = () => RESOURCES;

  return html`
    <${SelectEntry}
      id=${id}
      element=${element}
      label=${translate('Required Resource')}
      getValue=${getValue}
      setValue=${setValue}
      getOptions=${getOptions}
    />
  `;
}