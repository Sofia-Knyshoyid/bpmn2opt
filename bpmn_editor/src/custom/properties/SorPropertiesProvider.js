import { is } from 'bpmn-js/lib/util/ModelUtil';
import { DurationField } from './parts/DurationProps';
import { ResourceField } from './parts/ResourceProps';
import { CostField } from './parts/CostProps';
import { PropertiesField } from './parts/PropertiesProps';

export default function SorPropertiesProvider(propertiesPanel, translate) {
  this.getGroups = function (element) {
    return function (groups) {
      if (!is(element, 'bpmn:Task')) {
        return groups;
      }

      groups.push({
        id: 'sor-task',
        label: translate('Properties'),
        entries: [
          {
            id: 'duration',
            element: element,
            component: DurationField,
            isEdited: function () {
              return !!element.businessObject.duration;
            }
          },
          {
            id: 'resourceCompetencies',
            element: element,
            component: ResourceField,
            isEdited: function () {
              return !!element.businessObject.resourceCompetencies;
            }
          },
          {
            id: 'cost',
            element: element,
            component: CostField,
            isEdited: function () {
              return !!element.businessObject.cost;
            }
          },
          {
            id: 'properties',
            element: element,
            component: PropertiesField,
            isEdited: function () {
              return !!element.businessObject.properties;
            }
          }
        ]
      });

      return groups;
    };
  };

  propertiesPanel.registerProvider(500, this);
}

SorPropertiesProvider.$inject = ['propertiesPanel', 'translate'];