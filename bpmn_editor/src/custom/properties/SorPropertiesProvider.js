import { is } from 'bpmn-js/lib/util/ModelUtil';
import { DurationField } from './parts/DurationProps';
import { ResourceField } from './parts/ResourceProps';
import { CostField } from './parts/CostProps';
import { PropertiesField } from './parts/PropertiesProps';

const LOW_PRIORITY = 500;

export default function SorPropertiesProvider(propertiesPanel, translate) {
  this.getGroups = function (element) {
    return function (groups) {
      if (is(element, 'bpmn:Task')) {
        groups.push({
          id: 'sor-task',
          label: translate('Properties'),
          entries: [
            {
              id: 'duration',
              element,
              component: DurationField,
              isEdited: () => !!element.businessObject.duration
            },
            {
              id: 'requiredResource',
              element,
              component: ResourceField,
              isEdited: () => !!element.businessObject.requiredResource
            },
            {
              id: 'cost',
              element,
              component: CostField,
              isEdited: () => !!element.businessObject.cost
            },
            {
              id: 'properties',
              element,
              component: PropertiesField,
              isEdited: () => !!element.businessObject.properties
            }
          ]
        });
      }
      return groups;
    };
  };

  propertiesPanel.registerProvider(LOW_PRIORITY, this);
}

SorPropertiesProvider.$inject = ['propertiesPanel', 'translate'];