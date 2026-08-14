from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.step_contract_out_provenance_type_0 import StepContractOutProvenanceType0
from ..models.step_contract_out_sample_source_type_0 import StepContractOutSampleSourceType0
from ..models.step_contract_out_sources_item import StepContractOutSourcesItem
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.contract_field import ContractField
    from ..models.schema_drift import SchemaDrift
    from ..models.step_contract_out_json_schema import StepContractOutJsonSchema


T = TypeVar("T", bound="StepContractOut")


@_attrs_define
class StepContractOut:
    """What every downstream consumer reads: the pill menu, the form seeder,
    the validator. None of them knows where the schema came from — that is the
    point of resolving it in one place — except to *show* the provenance.

        Attributes:
            node_id (str):
            port (str):
            drift (Union[Unset, list['SchemaDrift']]):
            fields (Union[Unset, list['ContractField']]):
            json_schema (Union[Unset, StepContractOutJsonSchema]):
            provenance (Union[None, StepContractOutProvenanceType0, Unset]):
            run_id (Union[None, Unset, str]):
            sample_source (Union[None, StepContractOutSampleSourceType0, Unset]):
            sources (Union[Unset, list[StepContractOutSourcesItem]]):
    """

    node_id: str
    port: str
    drift: Union[Unset, list["SchemaDrift"]] = UNSET
    fields: Union[Unset, list["ContractField"]] = UNSET
    json_schema: Union[Unset, "StepContractOutJsonSchema"] = UNSET
    provenance: Union[None, StepContractOutProvenanceType0, Unset] = UNSET
    run_id: Union[None, Unset, str] = UNSET
    sample_source: Union[None, StepContractOutSampleSourceType0, Unset] = UNSET
    sources: Union[Unset, list[StepContractOutSourcesItem]] = UNSET

    def to_dict(self) -> dict[str, Any]:
        node_id = self.node_id

        port = self.port

        drift: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.drift, Unset):
            drift = []
            for drift_item_data in self.drift:
                drift_item = drift_item_data.to_dict()
                drift.append(drift_item)

        fields: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.fields, Unset):
            fields = []
            for fields_item_data in self.fields:
                fields_item = fields_item_data.to_dict()
                fields.append(fields_item)

        json_schema: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.json_schema, Unset):
            json_schema = self.json_schema.to_dict()

        provenance: Union[None, Unset, str]
        if isinstance(self.provenance, Unset):
            provenance = UNSET
        elif isinstance(self.provenance, StepContractOutProvenanceType0):
            provenance = self.provenance.value
        else:
            provenance = self.provenance

        run_id: Union[None, Unset, str]
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        sample_source: Union[None, Unset, str]
        if isinstance(self.sample_source, Unset):
            sample_source = UNSET
        elif isinstance(self.sample_source, StepContractOutSampleSourceType0):
            sample_source = self.sample_source.value
        else:
            sample_source = self.sample_source

        sources: Union[Unset, list[str]] = UNSET
        if not isinstance(self.sources, Unset):
            sources = []
            for sources_item_data in self.sources:
                sources_item = sources_item_data.value
                sources.append(sources_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "node_id": node_id,
                "port": port,
            }
        )
        if drift is not UNSET:
            field_dict["drift"] = drift
        if fields is not UNSET:
            field_dict["fields"] = fields
        if json_schema is not UNSET:
            field_dict["json_schema"] = json_schema
        if provenance is not UNSET:
            field_dict["provenance"] = provenance
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if sample_source is not UNSET:
            field_dict["sample_source"] = sample_source
        if sources is not UNSET:
            field_dict["sources"] = sources

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.contract_field import ContractField
        from ..models.schema_drift import SchemaDrift
        from ..models.step_contract_out_json_schema import StepContractOutJsonSchema

        d = dict(src_dict)
        node_id = d.pop("node_id")

        port = d.pop("port")

        drift = []
        _drift = d.pop("drift", UNSET)
        for drift_item_data in _drift or []:
            drift_item = SchemaDrift.from_dict(drift_item_data)

            drift.append(drift_item)

        fields = []
        _fields = d.pop("fields", UNSET)
        for fields_item_data in _fields or []:
            fields_item = ContractField.from_dict(fields_item_data)

            fields.append(fields_item)

        _json_schema = d.pop("json_schema", UNSET)
        json_schema: Union[Unset, StepContractOutJsonSchema]
        if isinstance(_json_schema, Unset):
            json_schema = UNSET
        else:
            json_schema = StepContractOutJsonSchema.from_dict(_json_schema)

        def _parse_provenance(data: object) -> Union[None, StepContractOutProvenanceType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                provenance_type_0 = StepContractOutProvenanceType0(data)

                return provenance_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, StepContractOutProvenanceType0, Unset], data)

        provenance = _parse_provenance(d.pop("provenance", UNSET))

        def _parse_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_sample_source(data: object) -> Union[None, StepContractOutSampleSourceType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                sample_source_type_0 = StepContractOutSampleSourceType0(data)

                return sample_source_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, StepContractOutSampleSourceType0, Unset], data)

        sample_source = _parse_sample_source(d.pop("sample_source", UNSET))

        sources = []
        _sources = d.pop("sources", UNSET)
        for sources_item_data in _sources or []:
            sources_item = StepContractOutSourcesItem(sources_item_data)

            sources.append(sources_item)

        step_contract_out = cls(
            node_id=node_id,
            port=port,
            drift=drift,
            fields=fields,
            json_schema=json_schema,
            provenance=provenance,
            run_id=run_id,
            sample_source=sample_source,
            sources=sources,
        )

        return step_contract_out
